"""Tests for core.paper_trading (isolated via conftest.isolated_data_dir)."""
from datetime import datetime
from unittest.mock import patch

import pandas as pd

from core.paper_trading import PaperTradingEngine


def test_engine_init():
    engine = PaperTradingEngine()
    wallets = engine.get_wallets()
    assert wallets["cash"] == 0.0
    assert wallets["total_deposited"] == 0.0


def test_daily_credit_auto_1000():
    engine = PaperTradingEngine()
    amt, msg = engine.add_daily_contribution()
    assert amt == 1000.0
    assert engine.get_wallets()["cash"] == 1000.0
    amt2, msg2 = engine.add_daily_contribution()
    assert amt2 == 0.0
    assert "Already credited" in msg2


def test_daily_credit_custom():
    engine = PaperTradingEngine()
    amt, msg = engine.add_daily_contribution(500.0)
    assert amt == 500.0
    assert engine.get_wallets()["cash"] == 500.0


def test_auto_buy_100k_capital():
    engine = PaperTradingEngine()
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is False

    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.save()
    ok, msg = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True, msg
    wallets = engine.get_wallets()
    assert abs(wallets["cash"] - 24.75) < 0.01
    assert wallets["invested"] == 500.0


def test_auto_buy_fractional_high_priced_stock():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 1000.0
    ok, msg = engine.auto_buy("TCS.NS", 3800.0, 3600.0)
    assert ok is True, msg
    pos = engine.get_position("TCS.NS")
    assert pos is not None
    assert 0 < pos["quantity"] < 1
    assert pos["invested_amount"] <= 500.0


def test_auto_buy_blocks_duplicate_open_position():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 2000.0
    ok1, _ = engine.auto_buy("IDEA.NS", 10.0, 9.0)
    ok2, msg2 = engine.auto_buy("IDEA.NS", 10.5, 9.5)
    assert ok1 is True
    assert ok2 is False
    assert "already open" in msg2.lower()


def test_auto_buy_insufficient_cash():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 100.0
    ok, _ = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is False


def test_sell_position_updates_gains_and_no_double_count():
    engine = PaperTradingEngine()
    engine.add_daily_contribution(1000.0)
    engine.set_auto_trade(True)
    ok, _ = engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    assert ok is True
    ok, _ = engine.sell_position("RELIANCE.NS", price=110.0)
    assert ok is True
    wallets = engine.get_wallets()
    assert len(engine.get_open_positions()) == 0
    assert wallets["invested"] == 0.0
    assert wallets["gains"] == wallets["realized_gains"]
    # Net portfolio = cash (no double count of realized gains already in cash)
    assert abs(wallets["total_portfolio"] - wallets["cash"]) < 0.01


def test_trade_history():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    trades = engine.get_trade_history()
    assert len(trades) == 1
    assert trades[0]["type"] == "BUY"
    assert trades[0]["symbol"] == "RELIANCE.NS"


def test_set_auto_trade():
    engine = PaperTradingEngine()
    engine.set_auto_trade(False)
    assert engine.portfolio["auto_trade_enabled"] is False
    engine.set_auto_trade(True)
    assert engine.portfolio["auto_trade_enabled"] is True


def test_get_daily_realized_pnl_empty():
    engine = PaperTradingEngine()
    assert engine.get_daily_realized_pnl() == 0.0


def test_check_daily_limits_loss_hit():
    engine = PaperTradingEngine()
    today = datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 90.0,
        "pnl": -600.0,
        "date": today,
        "reason": "Stop Loss Hit",
        "status": "CLOSED",
    })
    engine.save()
    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is False
    assert "Daily loss limit" in msg


def test_check_daily_limits_profit_hit():
    engine = PaperTradingEngine()
    today = datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 110.0,
        "pnl": 1200.0,
        "date": today,
        "reason": "Target Hit",
        "status": "CLOSED",
    })
    engine.save()
    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is False
    assert "Daily profit target" in msg


def test_check_daily_limits_within_bounds():
    engine = PaperTradingEngine()
    today = datetime.now().strftime("%Y-%m-%d")
    engine.trades.append({
        "type": "SELL",
        "symbol": "RELIANCE.NS",
        "price": 105.0,
        "pnl": 200.0,
        "date": today,
        "reason": "Manual Exit",
        "status": "CLOSED",
    })
    engine.save()
    allowed, msg = engine.check_daily_limits(daily_loss_limit=500.0, daily_profit_target=1000.0)
    assert allowed is True
    assert "₹200.00" in msg


def test_auto_sell_stop_loss_hit():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 94.0})
    assert len(results) == 1
    assert results[0]["success"] is True
    assert len(engine.get_open_positions()) == 0


def test_auto_sell_stop_loss_not_triggered():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 96.0})
    assert len(results) == 0
    assert len(engine.get_open_positions()) == 1


def test_realized_gains_preserved_across_price_update():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    engine.sell_position("RELIANCE.NS", price=110.0)
    realized_before = engine.portfolio.get("realized_gains", 0)

    engine.portfolio["cash"] = 525.0
    engine.auto_buy("IDEA.NS", 15.0, 14.0)
    engine.update_position_prices({"IDEA.NS": 16.0})

    realized_after = engine.portfolio.get("realized_gains", 0)
    assert realized_after == realized_before


def test_trade_journaling_notes_on_buy():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    ok, _ = engine.auto_buy("RELIANCE.NS", 100.0, 95.0, notes="Bullish breakout on volume")
    assert ok is True
    assert engine.get_trade_history()[0]["notes"] == "Bullish breakout on volume"


def test_trade_journaling_notes_on_sell():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    engine.sell_position("RELIANCE.NS", price=110.0, notes="Target reached")
    sell_trades = [t for t in engine.get_trade_history() if t["type"] == "SELL"]
    assert len(sell_trades) == 1
    assert sell_trades[0]["notes"] == "Target reached"


def test_update_trade_notes():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    ok, _ = engine.update_trade_notes(0, "Updated thesis: momentum fading")
    assert ok is True
    assert engine.trades[0]["notes"] == "Updated thesis: momentum fading"
    ok2, _ = engine.update_trade_notes(999, "test")
    assert ok2 is False


def test_trailing_stop_auto_update():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 10000.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    initial_trailing = engine.get_open_positions()["RELIANCE.NS"]["trailing_stop"]

    mock_df = pd.DataFrame({
        "Open": [100.0] * 30,
        "High": [101.0] * 30,
        "Low": [99.0] * 30,
        "Close": [100.0] * 30,
        "Volume": [1000] * 30,
    })
    mock_df.index = pd.date_range("2026-01-01", periods=30, freq="h")

    with patch("core.market_data.fetch_ohlcv", return_value=mock_df):
        updates = engine.update_trailing_stops({"RELIANCE.NS": 110.0}, atr_multiplier=2.0)
        assert len(updates) == 1
        assert updates[0]["new_stop"] > initial_trailing
        first_stop = updates[0]["new_stop"]

        engine.update_trailing_stops({"RELIANCE.NS": 105.0}, atr_multiplier=2.0)
        pos = engine.get_open_positions()["RELIANCE.NS"]
        assert pos["trailing_stop"] == first_stop


def test_export_trades_csv():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0, notes="Test trade")
    csv_data = engine.export_trades_csv()
    assert "RELIANCE.NS" in csv_data
    assert "Test trade" in csv_data
    assert "BUY" in csv_data


def test_export_positions_csv():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    csv_data = engine.export_positions_csv()
    assert "RELIANCE.NS" in csv_data
    assert "100.0" in csv_data


def test_auto_sell_stop_loss_includes_trailing_stop():
    engine = PaperTradingEngine()
    engine.set_auto_trade(True)
    engine.portfolio["cash"] = 525.0
    engine.auto_buy("RELIANCE.NS", 100.0, 95.0)
    engine.get_open_positions()["RELIANCE.NS"]["trailing_stop"] = 98.0
    results = engine.auto_sell_stop_losses({"RELIANCE.NS": 97.0})
    assert len(results) == 1
    assert results[0]["exit_type"] == "trailing_stop"
    assert len(engine.get_open_positions()) == 0
