"""
ScanService — pure business logic for the autonomous market intelligence & trading cycle.
No Streamlit imports. Thread-safe and independently testable.
"""
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path

from config import (
    ADAPTIVE_ENABLE_DEFAULT,
    ADAPTIVE_RETRAIN_DAYS_DEFAULT,
    ADAPTIVE_TUNE_LOG_FILE,
    AUTO_SELL_STOP_LOSS_DEFAULT,
    AUTO_SIGNAL_EXIT_DEFAULT,
    AUTO_TAKE_PROFIT_DEFAULT,
    AUTO_WATCHLIST_SYNC_DEFAULT,
    AUTONOMOUS_MARKET_DISCOVERY_DEFAULT,
    BACKTEST_FILE,
    BACKTEST_VALIDATION_TIMEFRAME_DEFAULT,
    CONVICTION_SIZING_DEFAULT,
    DAILY_CONTRIBUTION_DEFAULT,
    DAILY_LOSS_LIMIT_DEFAULT,
    DAILY_PROFIT_TARGET_DEFAULT,
    EOD_PROFIT_LOCK_DEFAULT,
    IST,
    MAX_PORTFOLIO_EXPOSURE_PERCENT,
    MAX_RISK_PER_TRADE_PERCENT,
    MAX_WATCHLIST_SIZE_DEFAULT,
    PARTIAL_PROFIT_BOOKING_DEFAULT,
    REQUIRE_BACKTEST_VALIDATION_DEFAULT,
    REQUIRE_POSITIVE_BACKTEST_DEFAULT,
    SCAN_MODE_DEFAULT,
    SIGNALS_LOG_FILE,
    STOP_LOSS_ATR_MULTIPLIER,
    TAKE_PROFIT_PERCENT_DEFAULT,
    TELEGRAM_BOT_TOKEN,
)
from core.app_helpers import (
    get_latest_scan_results,
    is_backtest_validated,
    load_json,
    load_settings,
    load_watchlist,
    record_notification,
    save_json,
    save_settings,
    save_watchlist,
)
from core.backtest import run_backtest
from core.database import record_scan_and_signals_db
from core.geopolitics import refresh_geopolitics
from core.market_data import (
    fetch_daily_history,
    fetch_ohlcv,
    fetch_ohlcv_parallel,
    get_current_price,
    get_market_status,
    get_market_status_detail,
    get_next_nse_open,
    get_symbol_market,
    is_market_open,
    is_symbol_market_open,
)
from core.market_discovery import (
    build_autonomous_scan_universe,
    build_nse_prep_universe,
    curate_watchlist,
    get_geopolitics_sector_plan,
    load_premarket_plan,
    save_premarket_plan,
    select_premarket_suggestions,
)
from core.notifications import TelegramNotifier, format_signal_message
from core.optimizer import auto_tune, load_best_params
from core.paper_trading import PaperTradingEngine
from core.risk_manager import calculate_conviction_allocation
from core.scheduler import AutoScanner
from core.signal_engine import analyze_asset


class ScanService:
    def __init__(self, engine: PaperTradingEngine, notification_callback=None):
        """
        Args:
            engine: PaperTradingEngine instance.
            notification_callback: optional callable(message, kind) invoked when
                running synchronously in the UI.
        """
        self.engine = engine
        self.notification_callback = notification_callback
        self._scan_lock = threading.RLock()

    def ensure_backtest_validation(self, items=None, geo_score=0, max_candidates=6):
        """
        Autonomously run a strategy validation backtest (1h/60d intraday-swing parity
        with automatic 1d/6mo fallback) when BACKTEST_FILE is missing, has 0 closed trades,
        or fails the positive-expectancy gate when enabled.
        """
        settings = load_settings()
        bt_tf = settings.get("backtest_timeframe", BACKTEST_VALIDATION_TIMEFRAME_DEFAULT)
        require_pos = bool(
            settings.get("require_positive_backtest", REQUIRE_POSITIVE_BACKTEST_DEFAULT)
        )
        if is_backtest_validated(require_positive=require_pos):
            return True, load_json(BACKTEST_FILE, {})

        candidates = items if items else load_watchlist()
        wl_syms = [
            it["symbol"] if isinstance(it, dict) else str(it)
            for it in (candidates or [])
        ]
        # Diversify validation candidates across asset classes (Large Cap, ETF, Gold, Mid/Small)
        priority_syms = ["NIFTYBEES.NS", "GOLDBEES.NS", "SUZLON.NS", "IDEA.NS", "RELIANCE.NS", "TCS.NS"]
        symbols = []
        for s in priority_syms:
            if s in wl_syms or not items:
                symbols.append(s)
        for s in wl_syms:
            if s not in symbols:
                symbols.append(s)

        tf_plans = [("60d", "1h"), ("6mo", "1d")] if bt_tf == "1h" else [("6mo", "1d")]
        self._notify(f"🧪 Running autonomous strategy validation backtest ({bt_tf})...", "info")
        tested = []
        for period, interval in tf_plans:
            for sym in symbols:
                if len(tested) >= max_candidates:
                    break
                try:
                    res = run_backtest(
                        sym,
                        period=period,
                        interval=interval,
                        initial_capital=10000,
                        geo_score=geo_score,
                        persist=False,
                    )
                    if res:
                        tested.append(res)
                except Exception:
                    continue
            if any(r.get("total_trades", 0) > 0 for r in tested):
                break

        # Prefer symbols that generated trades (and meet positive-expectancy gate when enabled)
        with_trades = [r for r in tested if r.get("total_trades", 0) > 0]
        if require_pos and with_trades:
            pos_trades = [
                r
                for r in with_trades
                if r.get("total_return_percent", 0.0) >= 0.0
                or r.get("profit_factor", 0.0) >= 1.0
            ]
            if pos_trades:
                with_trades = pos_trades
            else:
                best = max(
                    with_trades,
                    key=lambda r: (
                        r.get("total_return_percent", -999),
                        r.get("profit_factor", 0),
                    ),
                )
                save_json(BACKTEST_FILE, best)
                self._notify(
                    f"⚠️ Autonomous Backtest ({best['symbol']}) did not meet positive-expectancy gate "
                    f"(Return {best['total_return_percent']}%, PF {best.get('profit_factor', 0)}) — Auto Trade guarded.",
                    "warning",
                )
                return False, best

        if with_trades:
            best = max(
                with_trades,
                key=lambda r: (
                    r.get("total_return_percent", -999),
                    r.get("profit_factor", 0),
                    r.get("win_rate_percent", 0),
                    r.get("total_trades", 0),
                ),
            )
            save_json(BACKTEST_FILE, best)
            self._notify(
                f"🧪 Autonomous Backtest passed ({best['symbol']} • {best.get('timeframe', '6mo')}, "
                f"{best['total_trades']} trades): Return {best['total_return_percent']}%, "
                f"PF {best.get('profit_factor', 0)}, Win Rate {best['win_rate_percent']}%, "
                f"Max DD {best['max_drawdown_percent']}% — Auto Trade unlocked!",
                "success",
            )
            return True, best

        if tested:
            # Keep record for visibility but keep Auto Trade guarded if no trades triggered
            best = max(tested, key=lambda r: r.get("total_return_percent", -999))
            save_json(BACKTEST_FILE, best)
            self._notify(
                f"⚠️ Autonomous Backtest ran on {len(tested)} assets ({best['symbol']}), "
                f"but 0 setups qualified — waiting for stronger backtest signal.",
                "warning",
            )
            return False, best

        self._notify(
            "⚠️ Autonomous Backtest skipped: insufficient historical data right now. Scanning without auto-trade.",
            "warning",
        )
        return False, None

    @staticmethod
    def _score_item(item, df, geo_score, effective, best_params, params_source, sector_adj):
        """Run technical analysis and apply live geopolitics sector bonus for one market asset."""
        symbol = item["symbol"]
        analysis = analyze_asset(
            symbol, df, geopolitics_score=geo_score, params=best_params
        )
        for k, v in effective.items():
            analysis[f"effective_{k}"] = v
        analysis["params_source"] = params_source
        analysis["name"] = item.get("name", symbol)
        analysis["category"] = item.get("category", "")
        sector = item.get("sector") or item.get("category", "")
        analysis["sector"] = sector
        analysis["premarket_staged"] = bool(item.get("premarket_staged", False))
        geo_bonus = int(sector_adj.get(sector, 0))
        analysis["geo_sector_bonus"] = geo_bonus

        if analysis.get("price") is not None and geo_bonus != 0:
            adjusted_score = int(analysis["score"]) + geo_bonus
            analysis["score"] = adjusted_score
            analysis["signal_strength"] = int(
                round(max(0, min(100, ((adjusted_score + 5) / 10.0) * 100)))
            )
            buy_thresh = int(effective["buy_threshold"])
            if adjusted_score >= buy_thresh:
                analysis["signal"] = "BUY CANDIDATE"
            elif adjusted_score <= -2:
                analysis["signal"] = "EXIT REVIEW"
            elif adjusted_score == 2 and buy_thresh > 2:
                analysis["signal"] = "WATCH"
            else:
                analysis["signal"] = "WAIT"
            if geo_bonus > 0:
                analysis["reasons"].append(f"Geo Sector Tailwind ({sector}: +{geo_bonus})")
            else:
                analysis["reasons"].append(f"Geo Sector Headwind ({sector}: {geo_bonus})")
        return analysis

    def prepare_holiday_and_next_open_plan(
        self,
        geo=None,
        geo_plan=None,
        best_params=None,
        effective=None,
        params_source="default thresholds",
        now=None,
        force=False,
    ):
        """
        On NSE holidays, weekends, or off-hours, analyze previous trading days' data
        + geopolitics sentiment to stage suggested NSE stocks for the next market open.
        Does NOT execute NSE buy orders while NSE is closed.
        """
        settings = load_settings()
        geo = geo or refresh_geopolitics()
        geo_score = int(geo.get("score", 0) or 0)
        geo_plan = geo_plan or get_geopolitics_sector_plan(geo)
        next_open = get_next_nse_open(now=now)

        if not force:
            existing = load_premarket_plan()
            if existing.get("next_open_ist") == next_open.isoformat():
                try:
                    prep_dt = datetime.fromisoformat(existing.get("prepared_at", "2000-01-01"))
                    if prep_dt.tzinfo is None:
                        prep_dt = prep_dt.replace(tzinfo=IST)
                    age_mins = (datetime.now(IST) - prep_dt).total_seconds() / 60.0
                    geo_diff = abs(int(existing.get("geo_score", 0) or 0) - geo_score)
                    if age_mins < 180 and geo_diff < 2 and existing.get("suggestions"):
                        return existing
                except Exception:
                    pass

        if effective is None:
            effective = {
                "rsi_oversold": 30,
                "rsi_overbought": 70,
                "volume_ratio": 1.2,
                "atr_multiplier": float(
                    settings.get("stop_loss_atr_multiplier", STOP_LOSS_ATR_MULTIPLIER)
                ),
                "buy_threshold": 3,
                "rr_gate": 2.0,
                "geo_weight": 1,
            }

        nse_items, geo_plan = build_nse_prep_universe(
            load_watchlist(), self.engine.get_open_positions(), geo
        )
        syms = [it["symbol"] for it in nse_items if it.get("symbol")]
        if len(syms) <= 5:
            ohlcv_map = {s: fetch_ohlcv(s, period="1mo", interval="1h") for s in syms}
        else:
            ohlcv_map = fetch_ohlcv_parallel(syms, period="1mo", interval="1h", use_cache=True, max_workers=8)

        sector_adj = geo_plan.get("sector_adjustments", {})
        analyzed = []
        for it in nse_items:
            sym = it["symbol"]
            df = ohlcv_map.get(sym)
            if df is None or len(df) < 50:
                df = fetch_daily_history(sym, period="3mo", interval="1d", use_cache=True)
            analyzed.append(
                self._score_item(it, df, geo_score, effective, best_params, params_source, sector_adj)
            )

        plan = select_premarket_suggestions(
            analyzed,
            geo,
            geo_plan,
            next_open_dt=next_open,
            prep_reason=get_market_status_detail(now=now),
            max_suggestions=10,
        )
        save_premarket_plan(plan)

        # Auto-stage top holiday picks in watchlist when auto_watchlist_sync is enabled
        if settings.get("auto_watchlist_sync", AUTO_WATCHLIST_SYNC_DEFAULT):
            wl = load_watchlist()
            updated_wl, added, _ = curate_watchlist(
                wl,
                analyzed,
                geo_plan,
                self.engine.get_open_positions(),
                max_size=int(settings.get("max_watchlist_size", MAX_WATCHLIST_SIZE_DEFAULT)),
            )
            if added:
                save_watchlist(updated_wl)

        self._notify(
            f"📅 Pre-Market / Holiday Prep ({plan['prep_reason']}) staged {len(plan['suggestions'])} NSE picks "
            f"for next open ({plan['next_open_label']}, Geo: {plan['geo_regime']}).",
            "info",
        )
        return plan

    def run_scan_cycle(
        self,
        auto_trade=None,
        items=None,
        previous_results=None,
        respect_market_hours=False,
        discover_market=None,
        trade_open_markets_only=None,
    ):
        """
        Full autonomous market-intelligence & profit-oriented trading cycle:
          1. Credit daily virtual cash contribution (if new day)
          2. Refresh geopolitics sentiment & derive sector regime plan
          3. Autonomously run baseline backtest if missing (unlocking Auto Trade)
          4. Load settings + adaptive best params (auto-tune if due)
          5. Check daily circuit breakers
          6. Assemble full-market scan universe (open positions + watchlist + geopolitics-aligned MARKET_UNIVERSE)
          7. Concurrent OHLCV fetch + signal analysis + geopolitics sector bonus
          8. Auto-sell stop-losses / trailing stops, auto take-profits, EXIT REVIEW reversals, and NSE EOD profit lock
          9. Update ATR trailing stops on remaining positions
         10. Autonomously curate watchlist (promote top candidates, prune weak auto-added items)
         11. Rank BUY CANDIDATE setups by composite profit conviction -> auto_buy best opportunities first
         12. Persist scan log + settings + send Telegram summary

        Returns:
            (results: list[dict], geo: dict)
        """
        with self._scan_lock:
            settings = load_settings()
            scan_id = f"SCAN_{datetime.now(IST).strftime('%Y%m%d_%H%M%S_%f')}"

            # 1. Autonomous daily cash wallet credit
            daily_contrib = float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT))
            credited, credit_msg = self.engine.add_daily_contribution(amount=daily_contrib)
            if credited > 0:
                self._notify(credit_msg, "success")

            # 2. Geopolitics sentiment + macro sector plan
            geo = refresh_geopolitics()
            geo_score = geo.get("score", 0)
            geo_plan = get_geopolitics_sector_plan(geo)

            # 3. Resolve thresholds: adaptive params > defaults
            best_params = None
            params_source = "default thresholds"
            effective = {
                "rsi_oversold": 30,
                "rsi_overbought": 70,
                "volume_ratio": 1.2,
                "atr_multiplier": float(
                    settings.get("stop_loss_atr_multiplier", STOP_LOSS_ATR_MULTIPLIER)
                ),
                "buy_threshold": 3,
                "rr_gate": 2.0,
                "geo_weight": 1,
            }

            if settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT):
                best_params = load_best_params()
                tune_log = load_json(ADAPTIVE_TUNE_LOG_FILE, {})
                last_tune = tune_log.get("last_tune", None)
                retrain_days = int(
                    settings.get("adaptive_retrain_days", ADAPTIVE_RETRAIN_DAYS_DEFAULT)
                )
                need_tune = False
                if last_tune is None:
                    need_tune = True
                else:
                    try:
                        last_dt = datetime.fromisoformat(last_tune)
                        if last_dt.tzinfo is None:
                            last_dt = last_dt.replace(tzinfo=IST)
                        need_tune = datetime.now(IST) - last_dt > timedelta(days=retrain_days)
                    except Exception:
                        need_tune = True

                if need_tune:
                    tuned = auto_tune(symbols=items if items else None)
                    if tuned:
                        best_params = tuned
                        self._notify("Adaptive parameters auto-tuned from backtest sweep.", "info")

            if best_params:
                params_source = "adaptive tuned"
                effective = {
                    "rsi_oversold": best_params.get("rsi_oversold", 30),
                    "rsi_overbought": best_params.get("rsi_overbought", 70),
                    "volume_ratio": best_params.get("volume_ratio", 1.2),
                    "atr_multiplier": best_params.get("atr_multiplier", effective["atr_multiplier"]),
                    "buy_threshold": best_params.get("buy_threshold", 3),
                    "rr_gate": best_params.get("rr_gate", 2.0),
                    "geo_weight": best_params.get("geo_weight", 1),
                }

            # 4. Determine auto_trade state + autonomous backtest validation
            if auto_trade is None:
                auto_trade = bool(self.engine.portfolio.get("auto_trade_enabled", False))
            require_bt = bool(
                settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT)
            )
            require_pos = bool(
                settings.get("require_positive_backtest", REQUIRE_POSITIVE_BACKTEST_DEFAULT)
            )
            bt_valid = is_backtest_validated(require_positive=require_pos)
            if (auto_trade or respect_market_hours) and require_bt and not bt_valid:
                bt_valid, _ = self.ensure_backtest_validation(items=items, geo_score=geo_score)
            if auto_trade and require_bt and not bt_valid:
                auto_trade = False

            # 5. Build scan universe (full market discovery vs explicit items)
            watchlist = load_watchlist()
            open_positions = self.engine.get_open_positions()
            scan_mode = settings.get("scan_mode", SCAN_MODE_DEFAULT)

            if items is not None:
                eligible_items = list(items)
                if respect_market_hours:
                    open_syms = set(open_positions.keys())
                    if scan_mode == "active_markets":
                        eligible_items = [
                            it for it in eligible_items
                            if it.get("symbol") in open_syms or is_symbol_market_open(it.get("symbol", ""))
                        ]
                    elif scan_mode == "nse_only" and not is_market_open():
                        eligible_items = [
                            it for it in eligible_items if it.get("symbol") in open_syms
                        ]
                use_discovery = False
            else:
                use_discovery = (
                    bool(discover_market)
                    if discover_market is not None
                    else bool(settings.get("auto_market_discovery", AUTONOMOUS_MARKET_DISCOVERY_DEFAULT))
                )
                eligible_items, geo_plan = build_autonomous_scan_universe(
                    existing_watchlist=watchlist,
                    open_positions=open_positions,
                    geo_data=geo,
                    include_full_market=use_discovery,
                    respect_market_hours=respect_market_hours,
                    scan_mode=scan_mode,
                )

            # 6. Holiday / Off-Hours Previous-Day Preparation (never places NSE closed-market buys)
            if items is None and respect_market_hours and use_discovery and not is_market_open():
                self.prepare_holiday_and_next_open_plan(
                    geo=geo,
                    geo_plan=geo_plan,
                    best_params=best_params,
                    effective=effective,
                    params_source=params_source,
                    force=False,
                )

            # 6b. Daily circuit breakers
            daily_loss_limit = float(
                settings.get("daily_loss_limit", DAILY_LOSS_LIMIT_DEFAULT)
            )
            daily_profit_target = float(
                settings.get("daily_profit_target", DAILY_PROFIT_TARGET_DEFAULT)
            )
            limits_allowed, limits_msg = self.engine.check_daily_limits(
                daily_loss_limit, daily_profit_target
            )
            if not limits_allowed:
                self._notify(limits_msg, "warning")
                auto_trade = False

            if respect_market_hours and not eligible_items and not open_positions:
                return [], geo

            # 7. Concurrent OHLCV fetch + signal analysis
            symbols_to_fetch = [it["symbol"] for it in eligible_items if it.get("symbol")]
            # Preserve compatibility when unit tests patch core.scan_service.fetch_ohlcv directly
            if len(symbols_to_fetch) <= 5:
                ohlcv_by_symbol = {
                    sym: fetch_ohlcv(sym, period="1mo", interval="1h")
                    for sym in symbols_to_fetch
                }
            else:
                ohlcv_by_symbol = fetch_ohlcv_parallel(
                    symbols_to_fetch, period="1mo", interval="1h", use_cache=True, max_workers=8
                )

            if previous_results is None:
                previous_results = get_latest_scan_results()
            prev_by_symbol = {
                r["symbol"]: r
                for r in (previous_results or [])
                if isinstance(r, dict) and r.get("symbol")
            }

            sector_adj = geo_plan.get("sector_adjustments", {})
            results = []
            for item in eligible_items:
                symbol = item["symbol"]
                df = ohlcv_by_symbol.get(symbol)
                analysis = self._score_item(
                    item, df, geo_score, effective, best_params, params_source, sector_adj
                )

                prev = prev_by_symbol.get(symbol)
                price_increased = False
                trend_improved = False
                if prev:
                    prev_price = prev.get("price")
                    if analysis.get("price") and prev_price and analysis["price"] > prev_price:
                        price_increased = True
                    if int(analysis.get("signal_strength", 0)) > int(
                        prev.get("signal_strength", 0)
                    ):
                        trend_improved = True
                analysis["price_increased"] = price_increased
                analysis["trend_improved"] = trend_improved
                analysis["good_for_paper_trade"] = price_increased or trend_improved
                results.append(analysis)

            for idx, r in enumerate(results):
                sym = r.get("symbol", "")
                r["scan_id"] = scan_id
                if sym and not r.get("signal_id"):
                    r["signal_id"] = f"{scan_id}_{sym}_{idx}"

            # If a manual/24-7 scan ran while NSE is closed, also refresh Next-Open Gameplan with 0 extra fetches
            if items is None and not is_market_open() and use_discovery:
                nse_results = [r for r in results if get_symbol_market(r.get("symbol", "")) == "NSE"]
                if nse_results:
                    plan = select_premarket_suggestions(
                        nse_results,
                        geo,
                        geo_plan,
                        next_open_dt=get_next_nse_open(),
                        prep_reason=get_market_status_detail(),
                        max_suggestions=10,
                    )
                    save_premarket_plan(plan)

            analysis_by_symbol = {r["symbol"]: r for r in results if r.get("symbol")}

            # 8. Mark-to-market open positions + Stop-Loss + Take-Profit / EOD Profit Lock
            open_positions = self.engine.get_open_positions()
            current_prices = {}
            for symbol in list(open_positions.keys()):
                live_p = (analysis_by_symbol.get(symbol) or {}).get("price")
                if live_p is None:
                    live_p = get_current_price(symbol)
                if live_p:
                    current_prices[symbol] = live_p

            if current_prices:
                self.engine.update_position_prices(current_prices)

            auto_sell_results = []
            if settings.get("auto_sell_stop_loss", AUTO_SELL_STOP_LOSS_DEFAULT) and current_prices:
                auto_sell_results = self.engine.auto_sell_stop_losses(current_prices)
                for res in auto_sell_results:
                    if res["success"]:
                        self._notify(
                            f"Auto {res['exit_type']} Sell: {res['symbol']} @ ₹{res['price']}",
                            "warning",
                        )

            # Autonomous Partial Profit (+1.5R), Take-Profit, EXIT REVIEW Reversals, & EOD Profit Lock
            profit_exit_results = []
            if current_prices and self.engine.get_open_positions():
                profit_exit_results = self.engine.auto_take_profits_and_exits(
                    current_prices,
                    signal_by_symbol=analysis_by_symbol,
                    take_profit_pct=float(settings.get("take_profit_percent", TAKE_PROFIT_PERCENT_DEFAULT)),
                    enable_take_profit=bool(settings.get("auto_take_profit", AUTO_TAKE_PROFIT_DEFAULT)),
                    enable_signal_exit=bool(settings.get("auto_signal_exit", AUTO_SIGNAL_EXIT_DEFAULT)),
                    enable_eod_profit_lock=bool(settings.get("eod_profit_lock", EOD_PROFIT_LOCK_DEFAULT)),
                    enable_partial_profit=bool(settings.get("partial_profit_booking", PARTIAL_PROFIT_BOOKING_DEFAULT)),
                    scan_id=scan_id,
                )
                for res in profit_exit_results:
                    if res["success"]:
                        kind = "success" if res.get("estimated_pnl", 0) >= 0 else "warning"
                        self._notify(
                            f"{res['exit_type'].replace('_', ' ').title()}: {res['symbol']} @ ₹{res['price']} ({res['msg']})",
                            kind,
                        )

            # 9. Update trailing stops on remaining positions
            remaining_positions = self.engine.get_open_positions()
            trailing_updates = []
            if remaining_positions:
                trailing_prices = {
                    s: current_prices.get(s) or get_current_price(s)
                    for s in list(remaining_positions.keys())
                }
                trailing_updates = self.engine.update_trailing_stops(
                    trailing_prices,
                    atr_multiplier=float(effective["atr_multiplier"]),
                )
                for tu in trailing_updates:
                    self._notify(
                        f"Trailing Stop Updated: {tu['symbol']} → ₹{tu['new_stop']}",
                        "info",
                    )

            # 10. Autonomous Watchlist Curation (add top market discoveries, prune stale auto entries)
            added_watchlist = []
            removed_watchlist = []
            if use_discovery and settings.get("auto_watchlist_sync", AUTO_WATCHLIST_SYNC_DEFAULT):
                updated_wl, added_watchlist, removed_watchlist = curate_watchlist(
                    watchlist=watchlist,
                    scan_results=results,
                    geo_plan=geo_plan,
                    open_positions=self.engine.get_open_positions(),
                    max_size=int(settings.get("max_watchlist_size", MAX_WATCHLIST_SIZE_DEFAULT)),
                )
                if added_watchlist or removed_watchlist:
                    save_watchlist(updated_wl)
                if added_watchlist:
                    self._notify(
                        f"📌 Auto-Watchlist Added ({len(added_watchlist)}): {', '.join(added_watchlist)}",
                        "info",
                    )

            # 11. Rank BUY CANDIDATE opportunities across the whole market and auto_buy top picks
            if auto_trade and self.engine.portfolio.get("auto_trade_enabled", False):
                buy_pool = [
                    r for r in results
                    if r.get("signal") == "BUY CANDIDATE" and r.get("price")
                ]
                buy_pool.sort(
                    key=lambda r: (
                        r.get("score", 0),
                        1 if r.get("premarket_staged") else 0,
                        r.get("geo_sector_bonus", 0),
                        r.get("risk_reward_ratio", 0),
                        r.get("signal_strength", 0),
                    ),
                    reverse=True,
                )
                rr_gate = float(effective["rr_gate"])
                use_conviction = bool(settings.get("conviction_sizing", CONVICTION_SIZING_DEFAULT))
                restrict_closed_buys = (
                    bool(trade_open_markets_only)
                    if trade_open_markets_only is not None
                    else bool(respect_market_hours)
                )
                for analysis in buy_pool:
                    symbol = analysis["symbol"]
                    if restrict_closed_buys and not is_symbol_market_open(symbol):
                        analysis["auto_executed"] = False
                        analysis["auto_msg"] = (
                            f"Staged — {get_symbol_market(symbol)} market closed ({get_market_status_detail()})"
                        )
                        continue
                    if analysis.get("risk_reward_ratio", 0) < rr_gate:
                        analysis["auto_executed"] = False
                        analysis["auto_msg"] = f"R:R too low (< {rr_gate:.1f}:1)"
                        continue

                    allocated_debit = None
                    if use_conviction:
                        wallets_snap = self.engine.get_wallets()
                        allocated_debit = calculate_conviction_allocation(
                            base_debit=self.engine.portfolio.get(
                                "auto_debit_per_stock", settings.get("auto_debit", 500.0)
                            ),
                            available_cash=wallets_snap.get("cash", 0.0),
                            score=analysis.get("score", 0),
                            signal_strength=analysis.get("signal_strength", 50),
                            entry_price=analysis.get("price"),
                            stop_loss_price=analysis.get("stop_loss"),
                            max_risk_pct=float(
                                settings.get("max_risk_per_trade", MAX_RISK_PER_TRADE_PERCENT)
                            ),
                            max_exposure_pct=float(
                                settings.get("max_portfolio_exposure", MAX_PORTFOLIO_EXPOSURE_PERCENT)
                            ),
                            total_portfolio=wallets_snap.get("total_portfolio", 0.0),
                        )

                    signal_ctx = {
                        "rsi": analysis.get("rsi"),
                        "ema20": analysis.get("ema20"),
                        "ema50": analysis.get("ema50"),
                        "adx": analysis.get("adx"),
                        "vwap": analysis.get("vwap"),
                        "macd_signal": analysis.get("macd_signal"),
                        "volume_confirmed": analysis.get("volume_confirmed"),
                        "geo_score": geo_score,
                        "geo_regime": geo_plan.get("regime"),
                        "geo_sector_bonus": analysis.get("geo_sector_bonus", 0),
                        "score": analysis.get("score"),
                        "signal_strength": analysis.get("signal_strength"),
                        "risk_reward_ratio": analysis.get("risk_reward_ratio"),
                        "target_price": analysis.get("target_price"),
                        "allocated_amount": allocated_debit,
                        "params_source": params_source,
                        "scan_id": scan_id,
                        "signal_id": analysis.get("signal_id"),
                    }
                    ok, msg = self.engine.auto_buy(
                        symbol,
                        analysis["price"],
                        analysis["stop_loss"],
                        reason=f"Auto scan ({geo_plan.get('regime')}) - Score {analysis['score']}",
                        signal_context=signal_ctx,
                        debit_override=allocated_debit,
                        target_price=analysis.get("target_price"),
                        signal_id=analysis.get("signal_id"),
                        scan_id=scan_id,
                    )
                    analysis["auto_executed"] = ok
                    analysis["auto_msg"] = msg
                    if ok:
                        self._notify(
                            f"Auto Buy: {symbol} @ ₹{analysis['price']}", "success"
                        )

            # 12. Persist scan log + SQLite ACID lineage + update last_scan_time
            now_ist = datetime.now(IST)
            log_entry = {
                "scan_id": scan_id,
                "timestamp": str(now_ist),
                "market_status": get_market_status(),
                "market_status_detail": get_market_status_detail(),
                "geo_sentiment": geo.get("sentiment", "Neutral"),
                "geo_score": geo.get("score", 0),
                "geo_regime": geo_plan.get("regime"),
                "geo_favored_sectors": geo_plan.get("favored_sectors", []),
                "geo_summary": geo_plan.get("summary", ""),
                "auto_added_watchlist": added_watchlist,
                "auto_removed_watchlist": removed_watchlist,
                "results": results,
                "auto_sell_stop_losses": auto_sell_results,
                "profit_exits": profit_exit_results,
                "trailing_updates": trailing_updates,
            }
            record_scan_and_signals_db(scan_id, log_entry)
            logs = load_json(SIGNALS_LOG_FILE, [])
            if not isinstance(logs, list):
                logs = []
            logs.append(log_entry)
            if len(logs) > 100:
                logs = logs[-100:]
            save_json(SIGNALS_LOG_FILE, logs)

            settings["last_scan_time"] = now_ist.isoformat()
            save_settings(settings)

            if TELEGRAM_BOT_TOKEN and results:
                notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
                wallet = self.engine.get_wallets()
                # Send top prioritized results (avoid oversized Telegram message > 4096 chars)
                top_for_msg = sorted(
                    results,
                    key=lambda r: (
                        r.get("signal") == "BUY CANDIDATE",
                        r.get("signal") == "EXIT REVIEW",
                        r.get("score", 0),
                    ),
                    reverse=True,
                )[:25]
                msg = format_signal_message(top_for_msg, wallet, geo, get_market_status())
                notifier.send_to_all(msg)

            n_buy = sum(1 for r in results if r["signal"] == "BUY CANDIDATE")
            n_sell = len(auto_sell_results) + len(profit_exit_results)
            n_trail = len(trailing_updates)
            self._notify(
                f"Scan complete ({geo_plan.get('regime')}): {len(results)} market assets analyzed, "
                f"{n_buy} BUY, {n_sell} exits, {n_trail} trailing updates, "
                f"{len(added_watchlist)} added to watchlist",
                "info",
            )

            return results, geo

    @staticmethod
    def start_auto_scanner(scan_callback, interval_minutes=15, scan_mode="active_markets"):
        scanner = AutoScanner(
            scan_callback, interval_minutes=interval_minutes, scan_mode=scan_mode
        )
        scanner.start()
        return scanner

    @staticmethod
    def stop_auto_scanner(scanner):
        if scanner:
            scanner.stop()

    def _notify(self, message, kind="info"):
        record_notification(message, kind=kind)
        if self.notification_callback:
            try:
                self.notification_callback(message, kind)
            except Exception:
                pass


# ----------------------------------------------------------------------
# Process-wide singleton autonomous runtime (survives Streamlit hot-reloads)
# ----------------------------------------------------------------------
def _get_runtime_store():
    store = getattr(sys, "_aim_agent_runtime_store", None)
    if store is None:
        store = {
            "lock": threading.RLock(),
            "engine": None,
            "scan_service": None,
            "scanner": None,
        }
        setattr(sys, "_aim_agent_runtime_store", store)
    return store


def reset_shared_runtime():
    """Stop any running singleton scanner and reset cached engine/service (used in tests)."""
    store = _get_runtime_store()
    with store["lock"]:
        if store["scanner"] is not None:
            store["scanner"].stop()
            store["scanner"] = None
        store["engine"] = None
        store["scan_service"] = None


def get_shared_runtime():
    """
    Return the singleton (engine, scan_service) shared across all browser tabs/devices
    and preserved across Streamlit module hot-reloads.
    """
    store = _get_runtime_store()
    with store["lock"]:
        if store["engine"] is None or type(store["engine"]) is not PaperTradingEngine:
            store["engine"] = PaperTradingEngine()
        if store["scan_service"] is None or type(store["scan_service"]) is not ScanService:
            store["scan_service"] = ScanService(store["engine"])
        return store["engine"], store["scan_service"]


def get_shared_scanner():
    store = _get_runtime_store()
    with store["lock"]:
        return store["scanner"]


def start_autonomous_scanner(persist_setting=True):
    """Start (or reconfigure) the singleton autonomous scanner thread (never leaks across reloads)."""
    store = _get_runtime_store()
    with store["lock"]:
        engine, scan_service = get_shared_runtime()
        settings = load_settings()
        interval = int(settings.get("scan_interval_minutes", 15))
        scan_mode = settings.get("scan_mode", SCAN_MODE_DEFAULT)

        # If an older scanner thread exists from an earlier code version, stop it cleanly first
        existing_scanner = store["scanner"]
        if existing_scanner is not None and existing_scanner.is_alive():
            if type(existing_scanner) is not AutoScanner:
                existing_scanner.stop()
                store["scanner"] = None

        def _background_scan():
            cur_settings = load_settings()
            _, cur_service = get_shared_runtime()
            scanner_ref = store["scanner"]
            if scanner_ref is not None:
                scanner_ref.configure(
                    interval_minutes=cur_settings.get("scan_interval_minutes", 15),
                    scan_mode=cur_settings.get("scan_mode", SCAN_MODE_DEFAULT),
                )
            cur_service.run_scan_cycle(auto_trade=None, respect_market_hours=True)

        if store["scanner"] is None or not store["scanner"].is_alive():
            scanner = AutoScanner(
                _background_scan, interval_minutes=interval, scan_mode=scan_mode
            )
            store["scanner"] = scanner
            scanner.start()
            record_notification(
                f"Autonomous Scanner started (every {interval} min, mode: {scan_mode}).",
                kind="success",
            )
        else:
            store["scanner"].configure(interval_minutes=interval, scan_mode=scan_mode)

        if persist_setting:
            settings["auto_scan"] = True
            save_settings(settings)

        return store["scanner"]


def stop_autonomous_scanner(persist_setting=True):
    """Stop the singleton autonomous scanner thread."""
    store = _get_runtime_store()
    with store["lock"]:
        if store["scanner"] is not None:
            store["scanner"].stop()
            store["scanner"] = None
            record_notification("Autonomous Scanner paused.", kind="info")
        if persist_setting:
            settings = load_settings()
            settings["auto_scan"] = False
            save_settings(settings)


def ensure_autonomous_scanner_from_settings():
    """Auto-resume the singleton scanner on startup (and upgrade stale reload threads)."""
    settings = load_settings()
    if settings.get("auto_scan", False):
        scanner = get_shared_scanner()
        if (
            scanner is None
            or not scanner.is_alive()
            or type(scanner) is not AutoScanner
        ):
            return start_autonomous_scanner(persist_setting=False)
    return get_shared_scanner()
