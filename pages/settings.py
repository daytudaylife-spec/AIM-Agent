"""Settings page — risk, autonomous schedule, circuit breakers, adaptive learning, health check."""
import os
from pathlib import Path

import streamlit as st

from config import (
    ADAPTIVE_ENABLE_DEFAULT,
    ADAPTIVE_RETRAIN_DAYS_DEFAULT,
    ALLOW_FRACTIONAL_PAPER_DEFAULT,
    AUTO_DEBIT_PER_STOCK,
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
    DATA_DIR,
    DB_FILE,
    EOD_PROFIT_LOCK_DEFAULT,
    MAX_PORTFOLIO_EXPOSURE_PERCENT,
    MAX_RISK_PER_TRADE_PERCENT,
    MAX_WATCHLIST_SIZE_DEFAULT,
    PARTIAL_PROFIT_BOOKING_DEFAULT,
    REQUIRE_BACKTEST_VALIDATION_DEFAULT,
    REQUIRE_POSITIVE_BACKTEST_DEFAULT,
    SCAN_MODE_DEFAULT,
    SEGMENT_SYMBOLS,
    STOP_LOSS_ATR_MULTIPLIER,
    TAKE_PROFIT_PERCENT_DEFAULT,
    TELEGRAM_BOT_TOKEN,
)
from core.app_helpers import is_backtest_validated, load_settings, load_watchlist, save_settings
from core.database import get_lineage_stats
from core.market_data import get_market_status, get_market_status_detail
from core.optimizer import auto_tune, reset_adaptive
from core.scan_service import (
    get_shared_scanner,
    start_autonomous_scanner,
    stop_autonomous_scanner,
)
from core.ui_components import cache_preservation_notice, page_header, section_divider, section_header, status_card


def _build_segment_items(limit_per_segment=3):
    items = []
    for seg in ["Stocks", "ETF", "Gold", "Penny Stocks"]:
        items.extend(SEGMENT_SYMBOLS.get(seg, [])[:limit_per_segment])
    return items


def render(engine, push_notification, auto_scan_enabled, start_auto_scanner, stop_auto_scanner):
    """Render the responsive Settings page."""
    page_header(
        "⚙️ Settings & Autonomous Controls",
        "Configure risk limits, autonomous scheduler, circuit breakers & adaptive tuning",
    )

    settings = load_settings()

    # ---- Risk Management ----
    section_header("Risk Management & Allocation")
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        max_risk = st.number_input(
            "Max Risk per Trade (%)",
            min_value=0.1,
            max_value=10.0,
            value=float(settings.get("max_risk_per_trade", MAX_RISK_PER_TRADE_PERCENT)),
            step=0.1,
        )
        max_exposure = st.number_input(
            "Max Portfolio Exposure per Position (%)",
            min_value=1.0,
            max_value=100.0,
            value=float(settings.get("max_portfolio_exposure", MAX_PORTFOLIO_EXPOSURE_PERCENT)),
            step=1.0,
        )
        atr_mult = st.number_input(
            "Stop-Loss ATR Multiplier",
            min_value=0.5,
            max_value=5.0,
            value=float(settings.get("stop_loss_atr_multiplier", STOP_LOSS_ATR_MULTIPLIER)),
            step=0.25,
        )
    with col_r2:
        auto_debit = st.slider(
            "Auto Allocation per Stock (₹)",
            min_value=100.0,
            max_value=10000.0,
            value=float(min(10000.0, max(100.0, float(settings.get("auto_debit", AUTO_DEBIT_PER_STOCK))))),
            step=100.0,
        )
        daily_contrib = st.number_input(
            "Daily Virtual Contribution (₹)",
            min_value=0.0,
            max_value=100000.0,
            value=float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)),
            step=100.0,
        )
        allow_fractional = st.toggle(
            "Allow Fractional Paper Units (for stocks > allocation, e.g. TCS, RELIANCE, BTC)",
            value=bool(settings.get("allow_fractional_paper", ALLOW_FRACTIONAL_PAPER_DEFAULT)),
        )
        conviction_sizing = st.toggle(
            "Conviction-Weighted Position Sizing (1.0x–1.5x by score & risk guardrails)",
            value=bool(settings.get("conviction_sizing", CONVICTION_SIZING_DEFAULT)),
            help="Scales allocation from 1.0x to 1.5x base debit based on signal score/strength and portfolio exposure caps.",
        )

    section_divider()

    # ---- Autonomous Agent & Auto Trade ----
    section_header("Autonomous Agent & Auto Trade")
    current_auto_trade = bool(engine.portfolio.get("auto_trade_enabled", False))
    require_backtest = bool(
        settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT)
    )
    col_bt1, col_bt2 = st.columns(2)
    with col_bt1:
        bt_tf_opts = ["1h", "1d"]
        bt_tf_labels = {
            "1h": "1h (60d Intraday/Swing Parity — matches live scanner)",
            "1d": "1d (6mo Daily Swing Baseline)",
        }
        cur_bt_tf = settings.get("backtest_timeframe", BACKTEST_VALIDATION_TIMEFRAME_DEFAULT)
        bt_tf_idx = bt_tf_opts.index(cur_bt_tf) if cur_bt_tf in bt_tf_opts else 0
        backtest_timeframe = st.selectbox(
            "Autonomous Backtest Timeframe",
            bt_tf_opts,
            index=bt_tf_idx,
            format_func=lambda tf: bt_tf_labels[tf],
        )
    with col_bt2:
        require_positive_backtest = st.toggle(
            "Require Positive Backtest Expectancy (Return ≥ 0% or PF ≥ 1.0)",
            value=bool(settings.get("require_positive_backtest", REQUIRE_POSITIVE_BACKTEST_DEFAULT)),
            help="When enabled, autonomous backtest must pass positive expectancy before unlocking Auto Trade.",
        )

    backtest_exists = is_backtest_validated(require_positive=require_positive_backtest)

    auto_trade_toggle = st.toggle(
        f"Enable Auto Trade (₹{auto_debit:,.0f} per stock)",
        value=current_auto_trade,
        help="When ON, agent auto-buys on qualified BUY CANDIDATE signals during scans",
    )
    if auto_trade_toggle != current_auto_trade:
        if auto_trade_toggle and require_backtest and not backtest_exists:
            st.warning(
                "⚠️ Backtest validation required: Run a backtest on the **Backtest** page before enabling Auto Trade."
            )
        else:
            engine.set_auto_trade(auto_trade_toggle)
            settings["auto_trade"] = auto_trade_toggle
            save_settings(settings)
            st.success(f"Auto trade {'enabled' if auto_trade_toggle else 'disabled'}.")
            st.rerun()

    auto_sell_toggle = st.toggle(
        "Auto Sell Stop-Losses & Trailing Stops",
        value=bool(settings.get("auto_sell_stop_loss", AUTO_SELL_STOP_LOSS_DEFAULT)),
    )

    section_divider()
    section_header("🌐 Full-Market Discovery & EOD Profit Controls")
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        auto_market_discovery = st.toggle(
            "Scan Complete Market Universe (Geopolitics-Driven)",
            value=bool(settings.get("auto_market_discovery", AUTONOMOUS_MARKET_DISCOVERY_DEFAULT)),
            help="Discovers opportunities across all sectors in MARKET_UNIVERSE, not just your manual watchlist.",
        )
        auto_watchlist_sync = st.toggle(
            "Auto-Manage Watchlist (Add Top Candidates / Prune Weak)",
            value=bool(settings.get("auto_watchlist_sync", AUTO_WATCHLIST_SYNC_DEFAULT)),
        )
        max_watchlist_size = st.number_input(
            "Max Watchlist Size",
            min_value=10,
            max_value=100,
            value=int(settings.get("max_watchlist_size", MAX_WATCHLIST_SIZE_DEFAULT)),
            step=5,
        )
    with col_d2:
        auto_take_profit = st.toggle(
            "Auto Take-Profit on Target Hit",
            value=bool(settings.get("auto_take_profit", AUTO_TAKE_PROFIT_DEFAULT)),
        )
        partial_profit_booking = st.toggle(
            "Partial Profit Booking (50% at +1.5R + Move SL to Breakeven)",
            value=bool(settings.get("partial_profit_booking", PARTIAL_PROFIT_BOOKING_DEFAULT)),
        )
        take_profit_percent = st.number_input(
            "Fallback Take-Profit Target (%)",
            min_value=0.5,
            max_value=50.0,
            value=float(settings.get("take_profit_percent", TAKE_PROFIT_PERCENT_DEFAULT)),
            step=0.5,
        )
        auto_signal_exit = st.toggle(
            "Auto Exit on Bearish Reversal (EXIT REVIEW)",
            value=bool(settings.get("auto_signal_exit", AUTO_SIGNAL_EXIT_DEFAULT)),
        )
        eod_profit_lock = st.toggle(
            "NSE EOD Profit Lock (15:05–15:28 IST — Bank Gains Before Close)",
            value=bool(settings.get("eod_profit_lock", EOD_PROFIT_LOCK_DEFAULT)),
        )

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        scan_interval = st.number_input(
            "Scan Interval (minutes)",
            min_value=5,
            max_value=240,
            value=int(settings.get("scan_interval_minutes", 15)),
            step=5,
        )
    with col_s2:
        mode_options = ["active_markets", "all_24_7", "nse_only"]
        mode_labels = {
            "active_markets": "Active Markets (NSE + US + Crypto 24/7 by hours)",
            "all_24_7": "All Watchlist 24/7 (Paper/EOD Autonomous)",
            "nse_only": "NSE Hours Only (Mon–Fri 09:15–15:30 IST)",
        }
        cur_mode = settings.get("scan_mode", SCAN_MODE_DEFAULT)
        mode_idx = mode_options.index(cur_mode) if cur_mode in mode_options else 0
        scan_mode = st.selectbox(
            "Autonomous Market Schedule",
            mode_options,
            index=mode_idx,
            format_func=lambda m: mode_labels[m],
        )

    scanner = get_shared_scanner()
    scanner_running = scanner is not None and scanner.is_alive()
    auto_scan_toggle = st.toggle(
        "Enable Autonomous Background Scanning",
        value=scanner_running,
        help="Persists across page reloads and runs the singleton scanner automatically.",
    )
    if auto_scan_toggle != scanner_running:
        settings["scan_interval_minutes"] = int(scan_interval)
        settings["scan_mode"] = scan_mode
        save_settings(settings)
        if auto_scan_toggle:
            with st.spinner("Starting Auto Agent & verifying backtest validation..."):
                start_auto_scanner()
        else:
            stop_auto_scanner()
        st.rerun()

    section_divider()

    # ---- Daily Circuit Breakers ----
    section_header("Daily Circuit Breakers")
    col_dl, col_dp = st.columns(2)
    with col_dl:
        daily_loss_limit = st.number_input(
            "Daily Loss Limit (₹) — pause auto-trade if hit",
            min_value=0.0,
            value=float(settings.get("daily_loss_limit", DAILY_LOSS_LIMIT_DEFAULT)),
            step=100.0,
        )
    with col_dp:
        daily_profit_target = st.number_input(
            "Daily Profit Target (₹) — pause auto-trade if hit",
            min_value=0.0,
            value=float(settings.get("daily_profit_target", DAILY_PROFIT_TARGET_DEFAULT)),
            step=100.0,
        )

    section_divider()

    # ---- Adaptive Learning ----
    section_header("Adaptive Learning")
    col_ad1, col_ad2 = st.columns(2)
    with col_ad1:
        adaptive_enable = st.toggle(
            "Enable Adaptive Auto-Tune",
            value=bool(settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT)),
        )
    with col_ad2:
        adaptive_retrain_days = st.number_input(
            "Retrain Interval (days)",
            min_value=1,
            max_value=90,
            value=int(settings.get("adaptive_retrain_days", ADAPTIVE_RETRAIN_DAYS_DEFAULT)),
            step=1,
        )

    col_ab1, col_ab2 = st.columns(2)
    with col_ab1:
        if st.button("🧠 Auto Tune Now", type="primary", width="stretch"):
            with st.spinner("Running cached parameter sweep..."):
                tuned = auto_tune(symbols=_build_segment_items(3))
                if tuned:
                    st.success(f"Auto-tuned params saved: {tuned}")
                else:
                    st.warning("Insufficient trade data to auto-tune; keeping defaults.")
    with col_ab2:
        if st.button("Reset Adaptive State", width="stretch"):
            reset_adaptive()
            st.success("Adaptive state cleared.")

    section_divider()

    # ---- Save All Settings ----
    if st.button("💾 Save All Settings", type="primary", width="stretch"):
        settings["max_risk_per_trade"] = max_risk
        settings["max_portfolio_exposure"] = max_exposure
        settings["stop_loss_atr_multiplier"] = atr_mult
        settings["auto_debit"] = auto_debit
        settings["daily_contribution"] = daily_contrib
        settings["allow_fractional_paper"] = allow_fractional
        settings["conviction_sizing"] = conviction_sizing
        settings["backtest_timeframe"] = backtest_timeframe
        settings["require_positive_backtest"] = require_positive_backtest
        settings["auto_sell_stop_loss"] = auto_sell_toggle
        settings["auto_market_discovery"] = auto_market_discovery
        settings["auto_watchlist_sync"] = auto_watchlist_sync
        settings["max_watchlist_size"] = int(max_watchlist_size)
        settings["auto_take_profit"] = auto_take_profit
        settings["partial_profit_booking"] = partial_profit_booking
        settings["take_profit_percent"] = float(take_profit_percent)
        settings["auto_signal_exit"] = auto_signal_exit
        settings["eod_profit_lock"] = eod_profit_lock
        settings["scan_interval_minutes"] = int(scan_interval)
        settings["scan_mode"] = scan_mode
        settings["daily_loss_limit"] = daily_loss_limit
        settings["daily_profit_target"] = daily_profit_target
        settings["adaptive_enable"] = adaptive_enable
        settings["adaptive_retrain_days"] = int(adaptive_retrain_days)
        save_settings(settings)

        engine.set_auto_debit(auto_debit)
        engine.portfolio["daily_contribution"] = daily_contrib
        engine.save()

        if scanner_running and scanner is not None:
            scanner.configure(interval_minutes=int(scan_interval), scan_mode=scan_mode)

        st.success("All settings saved and applied to active engine & autonomous scanner.")

    section_divider()

    # ---- System Health Check ----
    section_header("🩺 System Health Check & Local ACID Ledger")
    lineage_stats = get_lineage_stats()
    st.caption(
        f"🗄️ SQLite WAL Ledger (`{DB_FILE.name}`, {lineage_stats['db_size_kb']} KB): "
        f"**{lineage_stats['scan_runs']}** scan runs • **{lineage_stats['signals']}** signals • "
        f"**{lineage_stats['trades']}** trades | Headless Worker: `python -m core.worker --interval {int(scan_interval)}`"
    )
    if st.button("🔍 Run System Health Check", width="stretch"):
        wallets = engine.get_wallets()
        positions = engine.get_open_positions()
        market_status = get_market_status()
        market_detail = get_market_status_detail()
        db_ok = Path(lineage_stats["db_path"]).exists()
        cash_val = wallets.get("cash", 0)
        cash_state = "pass" if cash_val >= auto_debit else ("info" if len(positions) > 0 else "fail")
        cash_label = (
            f"₹{cash_val:,.2f}"
            if cash_val >= auto_debit
            else (f"₹{cash_val:,.2f} (deployed in {len(positions)} open position(s))" if len(positions) > 0 else f"₹{cash_val:,.2f} (< ₹{auto_debit:,.0f})")
        )
        checks = [
            ("NSE Market", f"{market_detail} (Crypto 24/7 & Next-Open Prep active)" if market_status != "OPEN" else market_detail, "info" if market_status != "OPEN" else "pass"),
            ("SQLite WAL Ledger", f"OK ({lineage_stats['db_size_kb']} KB, {lineage_stats['trades']} trades)", "pass" if db_ok else "fail"),
            ("Backtest File", "EXISTS" if backtest_exists else "MISSING", "pass" if backtest_exists else "fail"),
            ("Telegram Bot Token", "CONFIGURED" if TELEGRAM_BOT_TOKEN else "NOT CONFIGURED", "pass" if TELEGRAM_BOT_TOKEN else "fail"),
            ("Auto Trade", "ENABLED" if engine.portfolio.get("auto_trade_enabled") else "DISABLED", "pass" if engine.portfolio.get("auto_trade_enabled") else "fail"),
            ("Autonomous Scanner", "RUNNING" if scanner_running else "PAUSED", "pass" if scanner_running else "fail"),
            ("Cash Wallet", cash_label, cash_state),
            ("Open Positions", str(len(positions)), "pass"),
            ("Watchlist Symbols", str(len(load_watchlist())), "pass" if len(load_watchlist()) > 0 else "fail"),
            ("Data Directory", "OK" if DATA_DIR.exists() else "MISSING", "pass" if DATA_DIR.exists() else "fail"),
        ]
        all_pass = True
        for name, status, state in checks:
            if state == "pass":
                st.success(f"✅ {name}: {status}")
            elif state == "info":
                st.info(f"🕒 {name}: {status}")
            else:
                st.error(f"❌ {name}: {status}")
                all_pass = False
        if all_pass:
            st.success("🎉 All systems operational!")
        else:
            st.warning("⚠️ Review any failed checks above before relying on live autonomous trading.")

    section_divider()

    # ---- System & Telegram Status (never echoes raw token) ----
    section_header("System & Secret Source")
    cache_preservation_notice()
    token_source = "Not configured"
    try:
        if st.secrets.get("TELEGRAM_BOT_TOKEN"):
            token_source = "Streamlit Cloud Secrets ☁️"
    except Exception:
        pass
    if os.getenv("TELEGRAM_BOT_TOKEN"):
        token_source = ".env / Environment Variable 📄"

    status_card(
        "System & Secret Source",
        [
            ("Storage", f"SQLite WAL ({DB_FILE.name}) + atomic JSON mirror under data/", "info"),
            ("Headless Worker", "python -m core.worker --interval 15 --mode active_markets", "info"),
            ("Market Data", "Yahoo Finance (period + interval isolated cache)", "info"),
            ("Timezone", "Asia/Kolkata (IST) + NSE Holiday Calendar", "info"),
            ("Segments", ", ".join(SEGMENT_SYMBOLS.keys()), "info"),
            (
                "Telegram Token",
                f"Configured ({token_source})" if TELEGRAM_BOT_TOKEN else "Not configured (.env or Secrets)",
                "success" if TELEGRAM_BOT_TOKEN else "warning",
            ),
        ],
    )
