"""Regression tests for ScanService, autonomous scheduler, cache isolation, and backtest math."""
from datetime import datetime
from unittest.mock import patch

import numpy as np
import pandas as pd

import config
from core.app_helpers import is_backtest_validated, load_notifications, load_watchlist, save_json, save_watchlist
from core.backtest import run_backtest
from core.database import ensure_sqlite_ledger, get_lineage_stats
from core.indicators import calculate_adx, calculate_vwap
from core.market_data import (
    _save_cache,
    fetch_ohlcv,
    get_market_status_detail,
    get_next_nse_open,
    get_nse_holiday_name,
    is_market_open,
    is_nse_eod_window,
    is_symbol_market_open,
)
from core.market_discovery import curate_watchlist, get_geopolitics_sector_plan, load_premarket_plan
from core.paper_trading import PaperTradingEngine
from core.risk_manager import calculate_conviction_allocation
from core.scan_service import ScanService
from core.scheduler import AutoScanner
from core.signal_engine import analyze_asset
from core.worker import main as worker_main


def _make_simple_df(n=5, start=100.0):
    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    close = np.linspace(start, start + n - 1, n)
    return pd.DataFrame(
        {"Open": close, "High": close + 1.0, "Low": close - 1.0, "Close": close, "Volume": np.full(n, 1000.0)},
        index=idx,
    )


def _make_bullish_df(n=101, start=100.0, step=1.0):
    """Build a realistic zig-zag uptrend ending on a strong up bar so EMA20>EMA50, MACD bullish, RSI < 70, and R:R >= 2."""
    idx = pd.date_range("2026-01-01", periods=n, freq="h")
    # Alternating +1.8/-0.8 steps ending on an up bar; boost last 2 up bars so MACD > signal
    diffs = np.array([1.8 * step if i % 2 == 0 else -0.8 * step for i in range(n)], dtype=float)
    diffs[-3:] = np.array([-0.5 * step, 2.2 * step, 3.0 * step])
    close = start + np.cumsum(diffs)
    high = close + 1.0
    low = close - 1.0
    # Prior swing high 16 bars ago gives structural target > 2x risk
    high[-16] = close[-1] + 25.0
    vol = np.full(n, 1000.0)
    vol[-1] = 5000.0
    return pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Volume": vol},
        index=idx,
    )


def test_signal_engine_ema50_distinct_from_ema20():
    df = _make_bullish_df(n=100, start=100.0, step=2.0)
    res = analyze_asset("RELIANCE.NS", df, geopolitics_score=5)
    assert res["ema20"] is not None
    assert res["ema50"] is not None
    assert res["ema20"] != res["ema50"], "ema50 must not mirror ema20"
    assert res["macd_signal"] in ("Bullish", "Bearish", "Neutral")


def test_market_data_cache_isolated_by_period_and_interval():
    short_df = _make_simple_df(n=5)
    long_df = _make_simple_df(n=80)
    _save_cache("RELIANCE.NS", short_df, period="5d", interval="1d")
    _save_cache("RELIANCE.NS", long_df, period="1mo", interval="1h")

    loaded_short = fetch_ohlcv("RELIANCE.NS", period="5d", interval="1d", use_cache=True)
    loaded_long = fetch_ohlcv("RELIANCE.NS", period="1mo", interval="1h", use_cache=True)
    assert len(loaded_short) == 5
    assert len(loaded_long) == 80


def test_market_hours_helpers():
    mon_open = datetime(2026, 12, 21, 10, 0, tzinfo=config.IST)
    mon_night = datetime(2026, 12, 21, 21, 0, tzinfo=config.IST)
    sat = datetime(2026, 12, 26, 12, 0, tzinfo=config.IST)

    assert is_market_open(now=mon_open) is True
    assert is_market_open(now=mon_night) is False
    assert is_market_open(now=sat) is False

    assert is_symbol_market_open("BTC-USD", now=sat) is True
    assert is_symbol_market_open("RELIANCE.NS", now=mon_open) is True
    assert is_symbol_market_open("RELIANCE.NS", now=mon_night) is False
    assert is_symbol_market_open("AAPL", now=mon_night) is True


def test_scan_service_with_open_position_and_default_watchlist():
    """Regression test: open position + missing watchlist.json must not raise TypeError or scan 0 items."""
    engine = PaperTradingEngine()
    engine.add_daily_contribution(2000.0)
    engine.set_auto_trade(True)
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    save_json(config.BACKTEST_FILE, {"total_return_percent": 10.0, "total_trades": 3})

    service = ScanService(engine)
    bull_df = _make_bullish_df(n=81, start=100.0, step=1.5)

    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 5, "reasons": [], "headlines": []}),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.fetch_ohlcv_parallel", return_value={s: bull_df for s in [w["symbol"] for w in config.DEFAULT_WATCHLIST] + ["HAL.NS", "TCS.NS"]}),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=120.0),
    ):
        results, geo = service.run_scan_cycle(auto_trade=True)

    assert len(results) >= len(config.DEFAULT_WATCHLIST)
    assert any(r["signal"] == "BUY CANDIDATE" for r in results)
    # Notifications persisted without requiring Streamlit session_state
    notifs = load_notifications()
    assert len(notifs) >= 1


def test_scan_service_records_signal_context_on_auto_buy():
    engine = PaperTradingEngine()
    engine.add_daily_contribution(2000.0)
    engine.set_auto_trade(True)
    save_json(config.BACKTEST_FILE, {"total_return_percent": 5.0, "total_trades": 2})

    service = ScanService(engine)
    bull_df = _make_bullish_df(n=81, start=100.0, step=1.5)

    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 6, "reasons": [], "headlines": []}),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=218.5),
    ):
        results, _ = service.run_scan_cycle(
            auto_trade=True,
            items=[{"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"}],
        )

    assert results[0]["auto_executed"] is True
    trades = engine.get_trade_history()
    assert len(trades) == 1
    ctx = trades[0]["signal_context"]
    assert ctx.get("rsi") is not None
    assert ctx.get("ema20") is not None
    assert ctx.get("ema50") is not None
    assert ctx.get("ema20") != ctx.get("ema50")
    assert ctx.get("macd_signal") in ("Bullish", "Bearish", "Neutral")


def test_backtest_monotonic_uptrend_zero_drawdown_and_true_win_rate():
    n = 120
    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    # Realistic oscillating uptrend with a swing high so R:R >= 2 triggers buys
    diffs = np.array([1.8 if i % 2 == 0 else -0.8 for i in range(n)], dtype=float)
    close = 100.0 + np.cumsum(diffs)
    high = close + 1.0
    low = close - 1.0
    high[55] = close[55] + 25.0
    df = pd.DataFrame(
        {"Open": close, "High": high, "Low": low, "Close": close, "Volume": np.full(n, 5000.0)},
        index=idx,
    )
    res = run_backtest("RELIANCE.NS", initial_capital=10000, geo_score=5, df=df, persist=False)
    assert res is not None
    # High-priced asset (> ₹1000) still simulates via fractional sizing & small txn cost
    assert res["max_drawdown_percent"] < 2.0
    if res["total_trades"] > 0:
        assert res["win_rate_percent"] == 100.0
        assert res["validation_passed"] is True


def test_scan_service_runs_autonomous_backtest_when_missing():
    """When BACKTEST_FILE is missing, ScanService autonomously runs backtest validation and unlocks Auto Trade."""
    engine = PaperTradingEngine()
    engine.add_daily_contribution(2000.0)
    engine.set_auto_trade(True)
    assert not config.BACKTEST_FILE.exists()

    service = ScanService(engine)
    bull_df = _make_bullish_df(n=81, start=100.0, step=1.5)
    daily_df = _make_bullish_df(n=120, start=100.0, step=1.0)

    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 5, "reasons": [], "headlines": []}),
        patch("core.backtest.fetch_daily_history", return_value=daily_df),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=218.5),
    ):
        results, _ = service.run_scan_cycle(
            auto_trade=None,
            items=[{"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"}],
        )

    assert config.BACKTEST_FILE.exists(), "Autonomous cycle must create BACKTEST_FILE when missing"
    assert results[0]["auto_executed"] is True, "Auto Trade must execute in the same cycle after autonomous backtest"
    notifs = load_notifications()
    assert any("Autonomous Backtest passed" in n["message"] for n in notifs)


def test_geopolitics_sector_plan_and_watchlist_curation():
    bear_geo = {"sentiment": "Bearish", "score": -5, "headlines": ["Global conflict tension boosts gold"], "reasons": []}
    plan = get_geopolitics_sector_plan(bear_geo)
    assert plan["regime"] == "DEFENSIVE_RISK_OFF"
    assert "Gold & Safe Haven" in plan["favored_sectors"]

    manual_wl = [{"symbol": "RELIANCE.NS", "name": "Reliance", "category": "Large Cap", "auto_added": False}]
    scan_results = [
        {
            "symbol": "GOLDBEES.NS",
            "name": "Nippon Gold BeES",
            "category": "Gold ETF",
            "sector": "Gold & Safe Haven",
            "signal": "BUY CANDIDATE",
            "score": 4,
            "signal_strength": 90,
            "geo_sector_bonus": 2,
            "risk_reward_ratio": 3.0,
            "price": 60.0,
        },
        {
            "symbol": "SUNPHARMA.NS",
            "name": "Sun Pharma",
            "category": "Pharma & Defensive",
            "sector": "Pharma & Defensive",
            "signal": "WATCH",
            "score": 2,
            "signal_strength": 70,
            "geo_sector_bonus": 1,
            "risk_reward_ratio": 2.2,
            "price": 1750.0,
        },
    ]
    updated, added, removed = curate_watchlist(manual_wl, scan_results, plan, open_positions={}, max_size=35)
    assert "GOLDBEES.NS" in added
    assert "SUNPHARMA.NS" in added
    assert any(w["symbol"] == "RELIANCE.NS" and not w.get("auto_added") for w in updated)
    assert any(w["symbol"] == "GOLDBEES.NS" and w.get("auto_added") for w in updated)


def test_auto_take_profits_signal_exit_and_eod_profit_lock():
    engine = PaperTradingEngine()
    engine.add_daily_contribution(5000.0)
    engine.set_auto_trade(True)
    # 1. Position hitting take profit
    engine.auto_buy("IDEA.NS", 10.0, 9.0, target_price=11.0)
    # 2. Position hitting EXIT REVIEW bearish reversal
    engine.auto_buy("YESBANK.NS", 20.0, 18.0, target_price=25.0)
    # 3. NSE position in net profit during 15:15 IST EOD window
    engine.auto_buy("SUZLON.NS", 50.0, 45.0, target_price=65.0)

    eod_time = datetime(2026, 12, 21, 15, 15, tzinfo=config.IST)
    assert is_nse_eod_window(now=eod_time) is True

    exits = engine.auto_take_profits_and_exits(
        current_prices={"IDEA.NS": 11.2, "YESBANK.NS": 19.5, "SUZLON.NS": 51.0},
        signal_by_symbol={
            "IDEA.NS": {"signal": "BUY CANDIDATE"},
            "YESBANK.NS": {"signal": "EXIT REVIEW", "score": -3, "rsi": 72},
            "SUZLON.NS": {"signal": "WAIT", "score": 1},
        },
        now=eod_time,
    )
    by_sym = {e["symbol"]: e for e in exits}
    assert by_sym["IDEA.NS"]["exit_type"] == "take_profit"
    assert by_sym["YESBANK.NS"]["exit_type"] == "signal_exit"
    assert by_sym["SUZLON.NS"]["exit_type"] == "eod_profit_lock"
    assert len(engine.get_open_positions()) == 0


def test_autonomous_scheduler_executes_callback():
    called = []
    scanner = AutoScanner(lambda: called.append(1), interval_minutes=15, scan_mode="all_24_7")
    with patch("core.scheduler.refresh_geopolitics", return_value={"score": 0}):
        scanner._should_attempt_scan(datetime.now(config.IST))
        assert scanner._should_attempt_scan(datetime.now(config.IST)) is True
        scanner.scan_callback()
        assert len(called) == 1


def test_indicators_adx_vwap_and_pullback_signal():
    df = _make_bullish_df(n=101, start=100.0, step=1.5)
    adx_series = calculate_adx(df["High"], df["Low"], df["Close"])
    vwap_series = calculate_vwap(df["High"], df["Low"], df["Close"], df["Volume"])
    assert adx_series is not None and float(adx_series.iloc[-1]) > 0
    assert vwap_series is not None and float(vwap_series.iloc[-1]) > 0

    res = analyze_asset("TCS.NS", df, geopolitics_score=4)
    assert res["adx"] is not None
    assert res["vwap"] is not None
    assert res["ema20"] > res["ema50"]
    assert res["signal"] in ("BUY CANDIDATE", "WATCH", "WAIT")


def test_nse_holiday_calendar_blocks_nse_allows_crypto():
    xmas_morning = datetime(2026, 12, 25, 11, 0, tzinfo=config.IST)
    xmas_eod = datetime(2026, 12, 25, 15, 15, tzinfo=config.IST)

    assert get_nse_holiday_name(xmas_morning) == "Christmas"
    assert is_market_open(now=xmas_morning) is False
    assert get_market_status_detail(now=xmas_morning) == "CLOSED (Christmas)"
    assert is_symbol_market_open("RELIANCE.NS", now=xmas_morning) is False
    assert is_symbol_market_open("BTC-USD", now=xmas_morning) is True
    assert is_nse_eod_window(now=xmas_eod) is False


def test_conviction_allocation_and_partial_profit_breakeven():
    high_alloc = calculate_conviction_allocation(
        base_debit=500.0,
        available_cash=5000.0,
        score=5,
        signal_strength=90,
        entry_price=100.0,
        stop_loss_price=92.0,
        total_portfolio=2000.0,
    )
    mid_alloc = calculate_conviction_allocation(
        base_debit=500.0,
        available_cash=5000.0,
        score=4,
        signal_strength=75,
        entry_price=100.0,
        stop_loss_price=92.0,
        total_portfolio=2000.0,
    )
    assert high_alloc == 750.0
    assert mid_alloc == 600.0

    engine = PaperTradingEngine()
    engine.add_daily_contribution(3000.0)
    engine.set_auto_trade(True)
    ok, _ = engine.auto_buy("IDEA.NS", 100.0, 90.0, target_price=140.0)
    assert ok is True

    # At price 116.0: R = 10 -> 1.5R = 115.0 (below full target 140.0) -> partial profit + breakeven SL
    exits = engine.auto_take_profits_and_exits(
        current_prices={"IDEA.NS": 116.0},
        signal_by_symbol={"IDEA.NS": {"signal": "HOLD", "score": 2}},
        take_profit_pct=40.0,
        enable_partial_profit=True,
        now=datetime(2026, 12, 21, 11, 0, tzinfo=config.IST),
    )
    assert len(exits) == 1
    assert exits[0]["exit_type"] == "partial_profit"
    assert exits[0]["success"] is True

    pos = engine.get_position("IDEA.NS")
    assert pos is not None
    assert pos["partial_booked"] is True
    assert pos["stop_loss"] >= 100.0
    assert pos["trailing_stop"] >= 100.0


def test_backtest_1h_parity_profit_factor_and_positive_gate():
    df_1h = _make_bullish_df(n=140, start=100.0, step=1.2)
    res = run_backtest("IDEA.NS", period="60d", interval="1h", df=df_1h, geo_score=5, persist=True)
    assert res is not None
    assert res["interval"] == "1h"
    assert res["timeframe"] == "1h (60d)"
    assert "profit_factor" in res
    assert len(res["equity_curve"][0]["date"]) > 10  # includes hour/minute timestamp

    save_json(
        config.BACKTEST_FILE,
        {"total_trades": 3, "total_return_percent": -4.0, "profit_factor": 0.4},
    )
    assert is_backtest_validated(require_positive=False) is True
    assert is_backtest_validated(require_positive=True) is False

    save_json(
        config.BACKTEST_FILE,
        {"total_trades": 3, "total_return_percent": 6.5, "profit_factor": 1.75},
    )
    assert is_backtest_validated(require_positive=True) is True


def test_sqlite_acid_lineage_and_headless_worker():
    engine = PaperTradingEngine()
    engine.add_daily_contribution(3000.0)
    engine.set_auto_trade(True)
    save_json(config.BACKTEST_FILE, {"total_return_percent": 8.0, "profit_factor": 2.0, "total_trades": 4})

    service = ScanService(engine)
    bull_df = _make_bullish_df(n=101, start=100.0, step=1.5)

    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 6, "reasons": [], "headlines": []}),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=218.5),
    ):
        results, _ = service.run_scan_cycle(
            auto_trade=True,
            items=[{"symbol": "IDEA.NS", "name": "Vodafone Idea", "category": "Penny/Small Cap"}],
        )

    assert config.DB_FILE.exists()
    assert results[0]["auto_executed"] is True
    stats = get_lineage_stats()
    assert stats["scan_runs"] >= 1
    assert stats["signals"] >= 1
    assert stats["trades"] >= 1
    assert stats["recent_lineage"][0]["scan_id"] == results[0]["scan_id"]
    assert stats["recent_lineage"][0]["signal_id"] == results[0]["signal_id"]

    with patch("core.scan_service.ScanService.run_scan_cycle", return_value=([], {"score": 0})) as mock_scan:
        rc = worker_main(["--once", "--mode", "all_24_7"])
    assert rc == 0
    assert mock_scan.called


def test_sqlite_auto_created_on_visit_and_holiday_premarket_to_open_flow():
    # 1. Even in an empty workspace before any trades, ensure_sqlite_ledger() creates aim_agent.db
    if config.DB_FILE.exists():
        config.DB_FILE.unlink()
    save_json(
        config.SIGNALS_LOG_FILE,
        [
            {
                "timestamp": "2026-12-24T15:00:00+05:30",
                "market_status": "OPEN",
                "geo_sentiment": "Bullish",
                "geo_score": 5,
                "geo_regime": "RISK_ON",
                "results": [
                    {"symbol": "TCS.NS", "signal": "BUY CANDIDATE", "score": 4, "price": 3900.0}
                ],
            }
        ],
    )
    ensure_sqlite_ledger()
    assert config.DB_FILE.exists()
    stats = get_lineage_stats()
    assert stats["scan_runs"] >= 1
    assert stats["signals"] >= 1

    # 2. Holiday (2026-12-25 Christmas): next open skips Sat/Sun -> Mon 2026-12-28 09:15 IST
    xmas = datetime(2026, 12, 25, 11, 0, tzinfo=config.IST)
    next_open = get_next_nse_open(now=xmas)
    assert next_open.strftime("%Y-%m-%d %H:%M") == "2026-12-28 09:15"

    engine = PaperTradingEngine()
    engine.add_daily_contribution(3000.0)
    engine.set_auto_trade(True)
    save_json(config.BACKTEST_FILE, {"total_return_percent": 9.0, "profit_factor": 2.0, "total_trades": 3})

    service = ScanService(engine)
    bull_df = _make_bullish_df(n=101, start=100.0, step=1.5)

    with (
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.fetch_ohlcv_parallel", return_value={"TCS.NS": bull_df, "GOLDBEES.NS": bull_df, "RELIANCE.NS": bull_df}),
        patch("core.scan_service.fetch_daily_history", return_value=bull_df),
    ):
        plan = service.prepare_holiday_and_next_open_plan(
            geo={"sentiment": "Bullish", "score": 5, "reasons": [], "headlines": []},
            now=xmas,
            force=True,
        )

    assert config.PREMARKET_PLAN_FILE.exists()
    assert plan["prep_reason"] == "CLOSED (Christmas)"
    assert plan["next_open_ist"].startswith("2026-12-28T09:15")
    assert len(plan["suggestions"]) >= 1
    # Holiday prep never places NSE buy orders while NSE is closed
    assert len(engine.get_open_positions()) == 0

    # 2b. With trade_open_markets_only=True during holiday, NSE BUY candidates are staged rather than bought
    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 6, "reasons": [], "headlines": []}),
        patch("core.scan_service.is_symbol_market_open", return_value=False),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=218.5),
    ):
        holiday_results, _ = service.run_scan_cycle(
            auto_trade=True,
            trade_open_markets_only=True,
            items=[{"symbol": "TCS.NS", "name": "TCS", "category": "Large Cap", "sector": "IT & Tech"}],
        )
    assert holiday_results[0]["auto_executed"] is False
    assert "Staged" in holiday_results[0]["auto_msg"]
    assert len(engine.get_open_positions()) == 0

    # 3. Once NSE opens, Auto Agent checks live geopolitics at that time & evaluates staged stocks
    loaded = load_premarket_plan()
    assert len(loaded.get("suggestions", [])) >= 1
    staged_sym = loaded["suggestions"][0]["symbol"]
    with (
        patch("core.scan_service.refresh_geopolitics", return_value={"sentiment": "Bullish", "score": 6, "reasons": [], "headlines": []}),
        patch("core.scan_service.is_symbol_market_open", return_value=True),
        patch("core.scan_service.fetch_ohlcv", return_value=bull_df),
        patch("core.market_data.fetch_ohlcv", return_value=bull_df),
        patch("core.scan_service.get_current_price", return_value=218.5),
    ):
        open_results, _ = service.run_scan_cycle(
            auto_trade=True,
            trade_open_markets_only=True,
            items=[{"symbol": staged_sym, "name": staged_sym, "category": "Large Cap", "sector": "IT & Tech", "premarket_staged": True}],
        )
    assert open_results[0]["premarket_staged"] is True
    assert open_results[0]["auto_executed"] is True
