"""
AIM-Agent - Streamlit Dashboard (responsive main-nav router & autonomous runtime)
No login, no signup, no external database. Everything local (JSON files).
"""
import html
import importlib
from pathlib import Path

import streamlit as st

import config
import core.scan_service as _scan_mod

if not hasattr(config, "PREMARKET_PLAN_FILE") or not hasattr(_scan_mod.ScanService, "prepare_holiday_and_next_open_plan"):
    import core.backtest
    import core.database
    import core.indicators
    import core.market_data
    import core.market_discovery
    import core.paper_trading
    import core.risk_manager
    import core.scheduler
    import core.signal_engine
    import core.ui_components

    _scan_mod.reset_shared_runtime()
    for _mod in (
        config,
        core.indicators,
        core.market_data,
        core.database,
        core.market_discovery,
        core.signal_engine,
        core.risk_manager,
        core.backtest,
        core.paper_trading,
        core.scheduler,
        core.ui_components,
        _scan_mod,
    ):
        importlib.reload(_mod)

from config import BACKTEST_FILE, GEOPOLITICS_FILE, REQUIRE_BACKTEST_VALIDATION_DEFAULT, SCAN_MODE_DEFAULT, SIGNALS_LOG_FILE
from core.app_helpers import (
    get_latest_scan_results,
    is_backtest_validated,
    load_json,
    load_notifications,
    load_settings,
    publish_notification,
)
from core.database import ensure_sqlite_ledger
from core.geopolitics import refresh_geopolitics
from core.market_data import get_market_status, get_market_status_detail
from core.scan_service import (
    ensure_autonomous_scanner_from_settings,
    get_shared_runtime,
    get_shared_scanner,
    start_autonomous_scanner,
    stop_autonomous_scanner,
)
from core.ui_components import render_html

# Import page modules
from pages.analytics import render as render_analytics
from pages.backtest import render as render_backtest
from pages.dashboard import render as render_dashboard
from pages.geopolitics import render as render_geopolitics
from pages.info import render as render_info
from pages.portfolio import render as render_portfolio
from pages.run_analysis import render as render_run_analysis
from pages.settings import render as render_settings
from pages.telegram_recipients import render as render_telegram_recipients
from pages.trade_history import render as render_trade_history
from pages.wallet import render as render_wallet
from pages.watchlist import render as render_watchlist_page


# ============================================================================
# PAGE CONFIG (Sidebar collapsed — navigation lives in main top nav)
# ============================================================================
st.set_page_config(
    page_title="AIM-Agent | Autonomous Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================================
# DESIGN SYSTEM - CSS
# ============================================================================
def load_css():
    """Load CSS file relative to app.py and inject into Streamlit."""
    css_path = Path(__file__).resolve().parent / "core" / "assets" / "style.css"
    try:
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        st.warning(f"CSS file not found: {css_path}")


load_css()


# ============================================================================
# SHARED AUTONOMOUS RUNTIME & SESSION STATE SYNC
# ============================================================================
ensure_sqlite_ledger()
engine, scan_service = get_shared_runtime()
st.session_state["engine"] = engine
st.session_state["scan_service"] = scan_service

# Auto-resume autonomous scanner if persisted in settings
scanner = ensure_autonomous_scanner_from_settings()
scanner_running = scanner is not None and scanner.is_alive()
st.session_state["scanner"] = scanner
st.session_state["auto_scan_enabled"] = scanner_running

if "geo_data" not in st.session_state:
    cached_geo = load_json(GEOPOLITICS_FILE, None)
    st.session_state["geo_data"] = cached_geo if isinstance(cached_geo, dict) else refresh_geopolitics()

# Sync latest notifications & scan results from disk (captures background scanner activity)
st.session_state["agent_notifications"] = load_notifications([])[-50:]

logs = load_json(SIGNALS_LOG_FILE, [])
latest_disk_ts = logs[-1].get("timestamp") if isinstance(logs, list) and logs else None
if "last_scan_results" not in st.session_state or (
    latest_disk_ts and latest_disk_ts != st.session_state.get("_last_loaded_scan_ts")
):
    st.session_state["last_scan_results"] = get_latest_scan_results()
    st.session_state["_last_loaded_scan_ts"] = latest_disk_ts


def push_notification(message, kind="info"):
    """Append a notification to session state and persistent storage."""
    publish_notification(st.session_state, message, kind)


def start_auto_scanner():
    """Validate backtest synchronously if missing, then start the singleton autonomous scanner."""
    cur_settings = load_settings()
    if cur_settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT) and not is_backtest_validated():
        scan_service.ensure_backtest_validation(
            geo_score=(st.session_state.get("geo_data") or {}).get("score", 0)
        )
    s = start_autonomous_scanner(persist_setting=True)
    st.session_state["scanner"] = s
    st.session_state["auto_scan_enabled"] = True
    return s


def stop_auto_scanner():
    """Stop the process-wide autonomous scanner."""
    stop_autonomous_scanner(persist_setting=True)
    st.session_state["scanner"] = None
    st.session_state["auto_scan_enabled"] = False


# ============================================================================
# TOP HEADER BAR & MAIN NAVIGATION MENU (Moved from sidebar to main nav)
# ============================================================================
settings = load_settings()
wallets = engine.get_wallets()
market_status = get_market_status()
market_detail = get_market_status_detail()
is_open = market_status == "OPEN"
scanner = get_shared_scanner()
scanner_running = scanner is not None and scanner.is_alive()
scan_interval = int(settings.get("scan_interval_minutes", 15))
scan_mode = settings.get("scan_mode", SCAN_MODE_DEFAULT)

nse_chip_cls = "chip-open" if is_open else "chip-closed"
nse_dot_cls = "open" if is_open else "closed"
agent_chip_cls = "chip-active" if scanner_running else ""
agent_label = f"🤖 Auto Agent: ACTIVE ({scan_interval}m)" if scanner_running else "🤖 Auto Agent: PAUSED"

render_html(
    f"""
    <div class="top-header-bar">
      <div class="brand-block">
        <div class="brand-logo">📊</div>
        <div>
          <h1 class="brand-title">AIM-Agent</h1>
          <p class="brand-subtitle">Autonomous Market Intelligence • Local-First • Paper Trading Only</p>
        </div>
      </div>
      <div class="status-strip">
        <span class="status-chip {nse_chip_cls}">
          <span class="status-dot {nse_dot_cls}"></span>
          NSE: {html.escape(market_detail)}
        </span>
        <span class="status-chip">₿ Crypto: 24/7</span>
        <span class="status-chip {agent_chip_cls}">{html.escape(agent_label)}</span>
        <span class="status-chip">💰 Cash: ₹{wallets['cash']:,.0f}</span>
        <span class="status-chip">🏦 Net: ₹{wallets['total_portfolio']:,.0f}</span>
      </div>
    </div>
    """
)

# Quick controls strip above main nav (safe buttons — zero widget-key state errors)
ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([1.2, 1.2, 2.6])
with ctrl_col1:
    if scanner_running:
        if st.button("⏸ Pause Auto Agent", key="top_pause_agent", width="stretch"):
            stop_auto_scanner()
            st.toast("Auto Agent paused.", icon="⏸")
            st.rerun()
    else:
        if st.button("▶ Start Auto Agent", key="top_start_agent", type="primary", width="stretch"):
            with st.spinner("Starting Auto Agent & verifying backtest validation..."):
                start_auto_scanner()
            if is_backtest_validated():
                st.toast(f"Auto Agent active (every {scan_interval}m, mode: {scan_mode}).", icon="✅")
            else:
                st.toast("Auto Agent active — waiting for sufficient market history to unlock Auto Trade.", icon="⚠️")
            st.rerun()

with ctrl_col2:
    if st.button("🔄 Run Scan Now", key="top_run_scan", width="stretch"):
        with st.spinner("Scanning markets..."):
            results, geo = scan_service.run_scan_cycle(
                auto_trade=None,
                trade_open_markets_only=(scan_mode != "all_24_7"),
            )
            st.session_state["last_scan_results"] = results
            st.session_state["geo_data"] = geo
            st.session_state["agent_notifications"] = load_notifications([])[-50:]
        st.rerun()

with ctrl_col3:
    auto_trade_on = bool(engine.portfolio.get("auto_trade_enabled", False))
    require_bt = bool(settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT))
    bt_ok = True if not require_bt else is_backtest_validated()
    trade_status = (
        "🟢 Auto Trade: ACTIVE"
        if (auto_trade_on and bt_ok)
        else ("🔒 Auto Trade: BACKTEST REQUIRED" if auto_trade_on else "⚪ Auto Trade: OFF")
    )
    st.caption(f"{trade_status} • Mode: `{scan_mode}` • Interval: `{scan_interval}m`")

PAGE_ICONS = {
    "Dashboard": "📊",
    "Wallet": "💰",
    "Run Analysis": "🔍",
    "Portfolio": "📈",
    "Trade History": "📜",
    "Watchlist": "📋",
    "Geopolitics": "🌍",
    "Analytics": "📉",
    "Backtest": "🧪",
    "Telegram Recipients": "📱",
    "Settings": "⚙️",
    "Info": "ℹ️",
}

PAGES = {
    "Dashboard": lambda: render_dashboard(
        engine,
        scan_service,
        st.session_state["geo_data"],
        push_notification,
        st.session_state["last_scan_results"],
    ),
    "Wallet": lambda: render_wallet(engine, push_notification),
    "Run Analysis": lambda: render_run_analysis(
        engine,
        scan_service,
        st.session_state["geo_data"],
        push_notification,
        st.session_state["last_scan_results"],
    ),
    "Portfolio": lambda: render_portfolio(engine, push_notification),
    "Trade History": lambda: render_trade_history(engine, push_notification),
    "Watchlist": lambda: render_watchlist_page(push_notification),
    "Geopolitics": lambda: render_geopolitics(push_notification),
    "Analytics": lambda: render_analytics(engine, push_notification),
    "Backtest": lambda: render_backtest(
        engine, push_notification, st.session_state["last_scan_results"]
    ),
    "Telegram Recipients": lambda: render_telegram_recipients(push_notification),
    "Settings": lambda: render_settings(
        engine,
        push_notification,
        st.session_state["auto_scan_enabled"],
        start_auto_scanner,
        stop_auto_scanner,
    ),
    "Info": lambda: render_info(push_notification),
}

page = st.radio(
    "Main Navigation",
    list(PAGES.keys()),
    format_func=lambda p: f"{PAGE_ICONS.get(p, '')} {p}",
    horizontal=True,
    index=0,
    key="main_nav",
    label_visibility="collapsed",
)

st.markdown('<div class="section-divider" style="margin: 0.75rem 0 1.25rem 0;"></div>', unsafe_allow_html=True)

# Render active page
PAGES[page]()

# Footer
st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
render_html(
    """
    <div class="app-footer">
      <p style="margin: 0;">AIM-Agent — Self-hosted, local-first autonomous market intelligence &amp; paper trading.</p>
      <p style="margin: 0.25rem 0 0 0;">No paid AI APIs • No external database • No real money at risk.</p>
    </div>
    """
)
