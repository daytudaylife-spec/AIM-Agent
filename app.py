"""
AIM-Agent - Streamlit Dashboard
No login, no signup, no external database. Everything local (JSON files).
Modern, accessible, responsive UI with consistent design system.
All Streamlit components rendered natively - no raw HTML wrapping of components.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
from pathlib import Path

from config import (
    IST, DEFAULT_WATCHLIST, DAILY_CONTRIBUTION_DEFAULT,
    WATCHLIST_FILE, PORTFOLIO_FILE, TRADES_FILE, RECIPIENTS_FILE,
    SETTINGS_FILE, SIGNALS_LOG_FILE, MARKET_CACHE_DIR, BACKTEST_FILE,
    MAX_RISK_PER_TRADE_PERCENT, MAX_PORTFOLIO_EXPOSURE_PERCENT,
    STOP_LOSS_ATR_MULTIPLIER, SEGMENT_SYMBOLS, TELEGRAM_BOT_TOKEN, AUTO_DEBIT_PER_STOCK,
    AUTO_TRADE_ENABLED_DEFAULT, GEOPOLITICS_SENTIMENT_DEFAULT,
    ADAPTIVE_ENABLE_DEFAULT, ADAPTIVE_RETRAIN_DAYS_DEFAULT, ADAPTIVE_TUNE_LOG_FILE,
    AUTO_SELL_STOP_LOSS_DEFAULT, DAILY_LOSS_LIMIT_DEFAULT, DAILY_PROFIT_TARGET_DEFAULT,
    REQUIRE_BACKTEST_VALIDATION_DEFAULT, load_settings, save_settings
)
from core.market_data import is_market_open, fetch_ohlcv, get_market_status, get_current_price, fetch_daily_history
from core.signal_engine import analyze_asset
from core.risk_manager import calculate_position_size, check_exposure
from core.paper_trading import PaperTradingEngine
from core.notifications import (
    TelegramNotifier, load_recipients, save_recipients,
    add_recipient, remove_recipient, toggle_recipient,
    format_signal_message
)
from core.geopolitics import refresh_geopolitics, set_manual_sentiment, load_json, save_json
from core.backtest import run_backtest
from core.scheduler import AutoScanner
from core.optimizer import load_best_params, auto_tune, reset_adaptive
import json

# ============================================================================
# PAGE CONFIG
# ============================================================================
st.set_page_config(
    page_title="AIM-Agent | Autonomous Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# DESIGN SYSTEM - CSS
# ============================================================================
st.markdown("""
<style>
/* Import Inter font */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* Hide Streamlit chrome */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
.stDeployButton {visibility: hidden;}
.stAppToolbar {visibility: hidden;}

/* Design tokens */
:root {
  --bg-body: #0f172a;
  --bg-card: #1e293b;
  --bg-card-hover: #2d3a52;
  --border: #334155;
  --border-focus: #38bdf8;
  --text-primary: #f1f5f9;
  --text-secondary: #cbd5e1;
  --text-muted: #94a3b8;
  --accent: #38bdf8;
  --accent-hover: #22d3ee;
  --success: #22c55e;
  --success-bg: rgba(34, 197, 94, 0.15);
  --success-border: rgba(34, 197, 94, 0.3);
  --success-text: #34d399;
  --warning: #f59e0b;
  --warning-bg: rgba(245, 158, 11, 0.15);
  --warning-border: rgba(245, 158, 11, 0.3);
  --warning-text: #fbbf24;
  --danger: #ef4444;
  --danger-bg: rgba(239, 68, 68, 0.15);
  --danger-border: rgba(239, 68, 68, 0.3);
  --danger-text: #fca5a5;
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --shadow-sm: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
  --shadow-md: 0 10px 15px -3px rgba(0, 0, 0, 0.3);
  --shadow-lg: 0 20px 25px -5px rgba(0, 0, 0, 0.4);
  --transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

html, body, .stApp {
  background: var(--bg-body);
  color: var(--text-primary);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.block-container {
  padding-top: 2rem;
  padding-bottom: 3rem;
  max-width: 1400px;
}

/* ===== Section Headers ===== */
.section-header {
  margin-bottom: 1.5rem;
}

.section-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 0.5rem 0;
  letter-spacing: -0.02em;
}

.section-subtitle {
  font-size: 0.875rem;
  color: var(--text-muted);
  margin: 0;
}

/* ===== Glass Cards ===== */
.glass-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
  margin-bottom: 1rem;
  box-shadow: var(--shadow-sm);
  transition: var(--transition);
}

.glass-card:hover {
  border-color: var(--border-focus);
  box-shadow: var(--shadow-md);
}

.glass-card.padding-sm {
  padding: 1rem;
}

/* ===== Metric Cards (Pure HTML/CSS) ===== */
.metric-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.25rem;
  box-shadow: var(--shadow-sm);
  transition: var(--transition);
  height: 100%;
  display: flex;
  flex-direction: column;
}

.metric-card:hover {
  border-color: var(--accent);
  box-shadow: var(--shadow-md);
}

.metric-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.5rem;
  display: block;
}

.metric-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.2;
  margin: 0;
}

.metric-value.accent { color: var(--accent); }
.metric-value.success { color: var(--success-text); }
.metric-value.warning { color: var(--warning-text); }
.metric-value.danger { color: var(--danger-text); }

.metric-caption {
  font-size: 0.7rem;
  color: var(--text-muted);
  margin-top: auto;
  margin-bottom: 0;
}

/* ===== Badges ===== */
.badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 700;
  line-height: 1;
  margin: 2px;
}

.badge-buy {
  background: var(--success-bg);
  color: var(--success-text);
  border: 1px solid var(--success-border);
}

.badge-watch {
  background: var(--warning-bg);
  color: var(--warning-text);
  border: 1px solid var(--warning-border);
}

.badge-exit {
  background: var(--danger-bg);
  color: var(--danger-text);
  border: 1px solid var(--danger-border);
}

.badge-wait {
  background: rgba(148, 163, 184, 0.15);
  color: #cbd5e1;
  border: 1px solid rgba(148, 163, 184, 0.3);
}

.badge-data {
  background: rgba(51, 65, 85, 0.15);
  color: var(--text-muted);
  border: 1px solid rgba(51, 65, 85, 0.3);
}

.badge-category {
  background: rgba(56, 189, 248, 0.15);
  color: var(--accent);
  border: 1px solid rgba(56, 189, 248, 0.3);
}

/* ===== Buttons ===== */
.stButton > button {
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-hover) 100%);
  color: #000;
  border: none;
  border-radius: var(--radius-md);
  font-weight: 600;
  padding: 0.7rem 1.4rem;
  transition: var(--transition);
  box-shadow: var(--shadow-sm);
  font-family: 'Inter', sans-serif;
}

.stButton > button:hover {
  background: linear-gradient(135deg, var(--accent-hover) 0%, #0891b2 100%);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

.stButton > button:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: 2px;
}

.stButton > button[kind="primary"] {
  background: linear-gradient(135deg, var(--success) 0%, #16a34a 100%);
  color: #fff;
  box-shadow: 0 4px 14px rgba(34, 197, 94, 0.3);
}

.stButton > button[kind="primary"]:hover {
  background: linear-gradient(135deg, #16a34a 0%, #15803d 100%);
  box-shadow: 0 8px 20px rgba(34, 197, 94, 0.4);
  color: #fff;
}

.stButton > button[kind="primary"]:focus-visible {
  outline: 2px solid var(--success);
  outline-offset: 2px;
}

/* Download buttons */
.stDownloadButton > button {
  background: linear-gradient(135deg, var(--warning) 0%, #d97706 100%);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-weight: 600;
  padding: 0.7rem 1.4rem;
  transition: var(--transition);
  box-shadow: var(--shadow-sm);
  font-family: 'Inter', sans-serif;
  width: 100%;
}

.stDownloadButton > button:hover {
  background: linear-gradient(135deg, #d97706 0%, #b45309 100%);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

/* ===== Sidebar ===== */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  border-right: 1px solid var(--border);
}

.sidebar-brand {
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-hover) 100%);
  padding: 1.5rem;
  border-radius: var(--radius-lg);
  margin-bottom: 1rem;
  text-align: center;
  box-shadow: var(--shadow-md);
}

.sidebar-brand h1 {
  margin: 0;
  color: #000;
  font-size: 1.25rem;
  font-weight: 700;
}

.sidebar-brand p {
  margin: 0.375rem 0 0 0;
  color: #000;
  font-size: 0.75rem;
  opacity: 0.9;
}

.market-status-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1rem;
  margin-bottom: 1rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.status-dot.open {
  background: var(--success);
  box-shadow: 0 0 8px var(--success);
}

.status-dot.closed {
  background: var(--danger);
  box-shadow: 0 0 8px var(--danger);
}

/* ===== Inputs ===== */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stSelectbox > div > div > select,
.stTextArea > div > div > textarea {
  background: var(--bg-card) !important;
  border: 1px solid var(--border) !important;
  color: var(--text-primary) !important;
  border-radius: var(--radius-sm) !important;
  font-family: 'Inter', sans-serif !important;
}

.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus,
.stSelectbox > div > div > select:focus {
  border-color: var(--border-focus) !important;
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2) !important;
  outline: none !important;
}

/* ===== Expanders ===== */
.stExpander {
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-md) !important;
  background: var(--bg-card) !important;
  margin-bottom: 0.75rem !important;
  transition: var(--transition);
}

.stExpander:hover {
  border-color: var(--border-focus) !important;
}

.stExpander header {
  color: var(--text-primary) !important;
  font-weight: 600 !important;
  font-size: 0.9rem !important;
}

/* ===== Tabs ===== */
.stTabs [data-baseweb="tab-list"] {
  background: var(--bg-card);
  border-radius: var(--radius-md);
  padding: 4px;
  gap: 4px;
  border: 1px solid var(--border);
}

.stTabs [data-baseweb="tab"] {
  background: transparent;
  border-radius: var(--radius-sm);
  color: var(--text-muted);
  font-weight: 500;
  font-size: 0.875rem;
  padding: 0.6rem 1rem;
}

.stTabs [aria-selected="true"] {
  background: var(--accent);
  color: #000;
  font-weight: 600;
}

/* ===== Notifications ===== */
.notif-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  margin-bottom: 6px;
  font-size: 0.85rem;
  font-family: 'Inter', sans-serif;
  transition: var(--transition);
}

.notif-pill:hover {
  border-color: var(--border-focus);
}

.notif-success { border-left: 3px solid var(--success); }
.notif-warning { border-left: 3px solid var(--warning); }
.notif-error { border-left: 3px solid var(--danger); }
.notif-info { border-left: 3px solid var(--accent); }

.notif-icon {
  font-size: 1rem;
}

.notif-message {
  flex: 1;
  min-width: 0;
}

.notif-time {
  font-size: 0.7rem;
  color: var(--text-muted);
  white-space: nowrap;
}

/* ===== Dataframe Styling ===== */
.stDataFrame {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--bg-card);
}

/* ===== Toggle Switch ===== */
.stToggle > div > button {
  background: var(--border);
}

.stToggle > div > button[aria-checked="true"] {
  background: var(--success);
}

.stToggle > div > button:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: 2px;
}

/* ===== Divider ===== */
.section-divider {
  border: none;
  border-top: 1px solid var(--border);
  margin: 2rem 0;
}

/* ===== Empty States ===== */
.empty-state {
  text-align: center;
  padding: 3rem 1rem;
  color: var(--text-muted);
}

.empty-state-icon {
  font-size: 3rem;
  margin-bottom: 1rem;
  display: block;
}

/* ===== Responsive ===== */
@media (max-width: 768px) {
  .block-container {
    padding-left: 1rem;
    padding-right: 1rem;
  }
  
  .section-title {
    font-size: 1.1rem;
  }
  
  .glass-card {
    padding: 1rem;
  }
}

/* ===== Focus Visible for keyboard navigation ===== */
*:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: 2px;
}

/* ===== Heatmap Table ===== */
.heatmap-cell {
  padding: 8px;
  text-align: center;
  border-radius: var(--radius-sm);
  font-weight: 600;
  font-size: 0.85rem;
}
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE
# ============================================================================
if 'engine' not in st.session_state:
    st.session_state.engine = PaperTradingEngine()

if 'scanner' not in st.session_state:
    st.session_state.scanner = None

if 'last_scan_results' not in st.session_state:
    st.session_state.last_scan_results = []

if 'auto_scan_enabled' not in st.session_state:
    st.session_state.auto_scan_enabled = False

if 'geo_data' not in st.session_state:
    st.session_state.geo_data = refresh_geopolitics()

if 'agent_notifications' not in st.session_state:
    st.session_state.agent_notifications = []

# ============================================================================
# HELPERS
# ============================================================================
def load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, default=str)

def load_watchlist():
    return load_json(WATCHLIST_FILE, DEFAULT_WATCHLIST)

def save_watchlist(watchlist):
    save_json(WATCHLIST_FILE, watchlist)

def load_settings():
    return load_json(SETTINGS_FILE, {
        "daily_contribution": DAILY_CONTRIBUTION_DEFAULT,
        "auto_debit": AUTO_DEBIT_PER_STOCK,
        "auto_trade": AUTO_TRADE_ENABLED_DEFAULT,
        "auto_sell_stop_loss": AUTO_SELL_STOP_LOSS_DEFAULT,
        "daily_loss_limit": DAILY_LOSS_LIMIT_DEFAULT,
        "daily_profit_target": DAILY_PROFIT_TARGET_DEFAULT,
        "geo_sentiment": GEOPOLITICS_SENTIMENT_DEFAULT,
        "auto_scan": False,
        "adaptive_enable": ADAPTIVE_ENABLE_DEFAULT,
        "adaptive_retrain_days": ADAPTIVE_RETRAIN_DAYS_DEFAULT,
        "last_scan_time": None
    })

def save_settings(settings):
    save_json(SETTINGS_FILE, settings)

def push_notification(message, kind="info"):
    notifications = st.session_state.agent_notifications
    notifications.append({
        "message": message,
        "kind": kind,
        "timestamp": datetime.now(IST).strftime("%H:%M:%S")
    })
    if len(notifications) > 50:
        st.session_state.agent_notifications = notifications[-50:]
    else:
        st.session_state.agent_notifications = notifications

def render_metric_card(label, value, value_class="", caption=""):
    """Render a metric card using pure HTML/CSS - no Streamlit components inside."""
    st.markdown(f"""
    <div class="metric-card">
      <span class="metric-label">{label}</span>
      <p class="metric-value {value_class}">{value}</p>
      {f'<p class="metric-caption">{caption}</p>' if caption else ''}
    </div>
    """, unsafe_allow_html=True)

def signal_badge(signal):
    """Return HTML badge for signal type."""
    classes = {
        "BUY CANDIDATE": "badge badge-buy",
        "WATCH": "badge badge-watch",
        "WAIT": "badge badge-wait",
        "EXIT REVIEW": "badge badge-exit",
        "DATA UNAVAILABLE": "badge badge-data"
    }
    cls = classes.get(signal, "badge badge-data")
    return f'<span class="{cls}">{signal}</span>'

def run_scan_cycle(auto_trade=False, items=None):
    """Full scan: geopolitics refresh -> auto-sell stop-losses -> daily limits -> market scan -> optional auto buy."""
    geo = refresh_geopolitics()
    st.session_state.geo_data = geo
    geo_score = geo.get("score", 0)

    settings = load_settings()
    best_params = None
    if settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT):
        best_params = load_best_params()
        tune_log = load_json(ADAPTIVE_TUNE_LOG_FILE, {})
        last_tune = tune_log.get("last_tune", None)
        need_tune = (last_tune is None or
                     datetime.now(IST) - datetime.fromisoformat(last_tune) >
                     timedelta(days=int(settings.get("adaptive_retrain_days", ADAPTIVE_RETRAIN_DAYS_DEFAULT))))
        if need_tune:
            with st.spinner("Auto-tuning signal parameters..."):
                tuned = auto_tune(symbols=items if items else None)
                if tuned:
                    best_params = tuned
                    st.success(f"Auto-tuned signal parameters (score {tuned.get('score', 0)}).")

    if best_params:
        params_source = "adaptive tuned"
        effective_rsi_oversold = best_params.get("rsi_oversold", 30)
        effective_rsi_overbought = best_params.get("rsi_overbought", 70)
        effective_volume_ratio = best_params.get("volume_ratio", 1.2)
        effective_atr_multiplier = best_params.get("atr_multiplier", 2.0)
        effective_buy_threshold = best_params.get("buy_threshold", 3)
        effective_rr_gate = best_params.get("rr_gate", 2.0)
        effective_geo_weight = best_params.get("geo_weight", 1)
    else:
        params_source = "default thresholds"
        effective_rsi_oversold = 30
        effective_rsi_overbought = 70
        effective_volume_ratio = 1.2
        effective_atr_multiplier = 2.0
        effective_buy_threshold = 3
        effective_rr_gate = 2.0
        effective_geo_weight = 1

    if items is None:
        items = load_watchlist()
    engine = st.session_state.engine

    # Daily limits check
    daily_loss_limit = float(settings.get("daily_loss_limit", DAILY_LOSS_LIMIT_DEFAULT))
    daily_profit_target = float(settings.get("daily_profit_target", DAILY_PROFIT_TARGET_DEFAULT))
    limits_allowed, limits_msg = engine.check_daily_limits(daily_loss_limit, daily_profit_target)
    if not limits_allowed:
        push_notification(limits_msg, kind="warning")
        auto_trade = False

    # Auto-sell stop-losses (including trailing stops)
    auto_sell_results = []
    if settings.get("auto_sell_stop_loss", AUTO_SELL_STOP_LOSS_DEFAULT):
        positions = engine.get_open_positions()
        if positions:
            current_prices = {}
            for symbol in positions:
                price = get_current_price(symbol)
                if price:
                    current_prices[symbol] = price
            auto_sell_results = engine.auto_sell_stop_losses(current_prices)
            for res in auto_sell_results:
                if res["success"]:
                    push_notification(f"Auto {res['exit_type']} Sell: {res['symbol']} @ ₹{res['price']}", kind="warning")

    # Auto-update trailing stops
    trailing_updates = engine.update_trailing_stops(
        {s: get_current_price(s) for s in engine.get_open_positions()},
        atr_multiplier=float(settings.get("stop_loss_atr_multiplier", STOP_LOSS_ATR_MULTIPLIER))
    )
    for tu in trailing_updates:
        push_notification(
            f"Trailing Stop Updated: {tu['symbol']} → ₹{tu['new_stop']}", kind="info"
        )

    # Market scan + signals
    results = []
    for item in items:
        symbol = item["symbol"]
        df = fetch_ohlcv(symbol, period="1mo", interval="1h")
        analysis = analyze_asset(symbol, df, geopolitics_score=geo_score, params=best_params)

        analysis["params_source"] = params_source
        analysis["effective_rsi_oversold"] = effective_rsi_oversold
        analysis["effective_rsi_overbought"] = effective_rsi_overbought
        analysis["effective_volume_ratio"] = effective_volume_ratio
        analysis["effective_atr_multiplier"] = effective_atr_multiplier
        analysis["effective_buy_threshold"] = effective_buy_threshold
        analysis["effective_rr_gate"] = effective_rr_gate
        analysis["effective_geo_weight"] = effective_geo_weight
        analysis["category"] = item.get("category", "")

        previous_results = {r["symbol"]: r for r in st.session_state.get("last_scan_results", [])}
        prev = previous_results.get(symbol)
        price_increased = False
        trend_improved = False
        if prev:
            prev_price = prev.get("price")
            if analysis["price"] and prev_price and analysis["price"] > prev_price:
                price_increased = True
            if int(analysis.get("signal_strength", 0)) > int(prev.get("signal_strength", 0)):
                trend_improved = True
        analysis["price_increased"] = price_increased
        analysis["trend_improved"] = trend_improved
        analysis["good_for_paper_trade"] = price_increased or trend_improved

        if auto_trade and engine.portfolio.get("auto_trade_enabled", False):
            if analysis["signal"] == "BUY CANDIDATE" and analysis["price"]:
                if analysis.get("risk_reward_ratio", 0) < 2:
                    analysis["auto_executed"] = False
                    analysis["auto_msg"] = "R:R too low (< 2:1)"
                else:
                    ok, msg = engine.auto_buy(
                        symbol,
                        analysis["price"],
                        analysis["stop_loss"],
                        reason=f"Auto scan - Score {analysis['score']}"
                    )
                    if ok:
                        analysis["auto_executed"] = True
                        analysis["auto_msg"] = msg
                        push_notification(f"Auto Buy: {symbol} @ ₹{analysis['price']}", kind="success")
                    else:
                        analysis["auto_executed"] = False
                        analysis["auto_msg"] = msg

        results.append(analysis)

    log_entry = {
        "timestamp": str(datetime.now(IST)),
        "market_status": get_market_status(),
        "geo_sentiment": geo.get("sentiment", "Neutral"),
        "geo_score": geo.get("score", 0),
        "results": results,
        "auto_sell_stop_losses": auto_sell_results,
        "trailing_updates": trailing_updates
    }
    logs = load_json(SIGNALS_LOG_FILE, [])
    logs.append(log_entry)
    if len(logs) > 100:
        logs = logs[-100:]
    save_json(SIGNALS_LOG_FILE, logs)

    st.session_state.last_scan_results = results

    notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
    if TELEGRAM_BOT_TOKEN:
        wallet = engine.get_wallets()
        msg = format_signal_message(results, wallet, geo, get_market_status())
        notifier.send_to_all(msg)

    n_buy = sum(1 for r in results if r["signal"] == "BUY CANDIDATE")
    n_sell = len(auto_sell_results)
    n_trail = len(trailing_updates)
    push_notification(
        f"Scan complete: {len(results)} analyzed, {n_buy} BUY, {n_sell} stop-loss sells, {n_trail} trailing updates",
        kind="info"
    )

    return results, geo

def start_auto_scanner():
    def callback():
        run_scan_cycle(auto_trade=True)
    scanner = AutoScanner(callback, interval_minutes=60)
    scanner.start()
    st.session_state.scanner = scanner
    st.session_state.auto_scan_enabled = True

def stop_auto_scanner():
    if st.session_state.scanner:
        st.session_state.scanner.stop()
    st.session_state.scanner = None
    st.session_state.auto_scan_enabled = False

# ============================================================================
# SIDEBAR
# ============================================================================
st.sidebar.markdown("""
<div class="sidebar-brand">
  <h1>📊 AIM-Agent</h1>
  <p>Autonomous Market Intelligence</p>
</div>
""", unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-subtitle">Local Only • No Login • No Database</div>', unsafe_allow_html=True)

page = st.sidebar.radio(
    "Navigate",
    ["Dashboard", "Wallet", "Run Analysis", "Portfolio", "Trade History",
     "Watchlist", "Geopolitics", "Analytics", "Backtest", "Telegram Recipients", "Settings", "Info"],
    index=0
)

market_status = get_market_status()
is_open = market_status == "OPEN"
dot_color = "#22c55e" if is_open else "#ef4444"
status_text = "OPEN" if is_open else "CLOSED"

st.sidebar.markdown(f"""
<div class="market-status-card">
  <span class="status-dot {'open' if is_open else 'closed'}" style="background: {dot_color};"></span>
  <strong style="color: var(--text-primary);">🇮🇳 NSE Market: {status_text}</strong>
</div>
""", unsafe_allow_html=True)

st.sidebar.divider()

# ============================================================================
# DASHBOARD
# ============================================================================
if page == "Dashboard":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("AIM-Agent")
    st.markdown('<div class="section-subtitle">Autonomous Indian Market Intelligence • Paper Trading • Real-time Signals</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    engine = st.session_state.engine
    settings = load_settings()
    engine.add_daily_contribution()

    geo = refresh_geopolitics()
    st.session_state.geo_data = geo

    wallets = engine.get_wallets()

    # ===== Wallet Metrics (Pure HTML/CSS cards) =====
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card("💰 Cash Wallet", f"₹{wallets['cash']:,.2f}", "", "Available for new investments")
    with col2:
        render_metric_card("📈 Invested Wallet", f"₹{wallets['invested']:,.2f}", "accent", "Principal locked in positions")
    with col3:
        pnl_class = "success" if wallets['gains'] >= 0 else "danger"
        render_metric_card("💎 Gains Wallet", f"₹{wallets['gains']:,.2f}", pnl_class, "Realized + Unrealized P&L")
    with col4:
        render_metric_card("🏦 Total Deposited", f"₹{wallets['total_deposited']:,.2f}", "", "Total virtual capital")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ===== Wallet Allocation + Geopolitics =====
    col_chart, col_geo = st.columns([1, 1.2])

    with col_chart:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Wallet Allocation</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        fig_wallet = go.Figure(data=[go.Pie(
            labels=["Cash", "Invested", "Gains"],
            values=[wallets['cash'], wallets['invested'], max(wallets['gains'], 0)],
            hole=0.5,
            marker=dict(colors=["#38bdf8", "#22c55e", "#f59e0b"], line=dict(color="#0f172a", width=2)),
            textinfo="label+percent",
            hoverinfo="label+value",
            textfont=dict(size=11, color="#f1f5f9")
        )])
        fig_wallet.update_layout(
            showlegend=False,
            margin=dict(t=10, b=10, l=10, r=10),
            height=280,
            font=dict(size=11, color="#94a3b8"),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig_wallet, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    with col_geo:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">🌍 Geopolitics Sentiment</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        sentiment = geo.get("sentiment", "Neutral")
        score = geo.get("score", 0)
        color = "#22c55e" if score >= 3 else ("#ef4444" if score <= -3 else "#f59e0b")
        st.markdown(f"""
        <div style="border-left: 4px solid {color}; padding-left: 1rem; margin-bottom: 1rem;">
          <div style="display: flex; justify-content: space-between; align-items: center;">
            <div>
              <div class="metric-label">Sentiment</div>
              <div style="font-size: 1.25rem; font-weight: 700; color: var(--text-primary);">{sentiment}</div>
            </div>
            <div style="text-align: right;">
              <div class="metric-label">Score /10</div>
              <div style="font-size: 1.25rem; font-weight: 700; color: {color};">{score}</div>
            </div>
          </div>
        </div>
        <div style="font-size: 0.75rem; color: var(--text-muted);">
          Last Refresh: {geo.get('last_refresh', 'N/A')[:16]}
        </div>
        """, unsafe_allow_html=True)
        if geo.get("reasons"):
            with st.expander("View Reasons", expanded=False):
                for r in geo["reasons"]:
                    st.write(f"• {r}")
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ===== Sector Heatmap =====
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">🔥 Sector Heatmap</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    if st.session_state.last_scan_results:
        results = st.session_state.last_scan_results
        # Group by category
        cat_data = {}
        for r in results:
            cat = r.get("category", "Unknown")
            if cat not in cat_data:
                cat_data[cat] = {"buy": 0, "watch": 0, "wait": 0, "exit": 0, "total": 0}
            cat_data[cat]["total"] += 1
            sig = r["signal"]
            if sig == "BUY CANDIDATE":
                cat_data[cat]["buy"] += 1
            elif sig == "WATCH":
                cat_data[cat]["watch"] += 1
            elif sig == "EXIT REVIEW":
                cat_data[cat]["exit"] += 1
            else:
                cat_data[cat]["wait"] += 1

        # Build heatmap data
        heatmap_cats = list(cat_data.keys())
        heatmap_z = []
        heatmap_text = []
        for cat in heatmap_cats:
            d = cat_data[cat]
            buy_pct = round((d["buy"] / d["total"]) * 100, 1) if d["total"] > 0 else 0
            heatmap_z.append([buy_pct])
            heatmap_text.append([f"{buy_pct}% Buy ({d['buy']}/{d['total']})"])

        fig_heat = go.Figure(data=go.Heatmap(
            z=heatmap_z,
            x=["Buy Signal %"],
            y=heatmap_cats,
            colorscale=[[0, "#ef4444"], [0.5, "#f59e0b"], [1, "#22c55e"]],
            text=heatmap_text,
            hoverinfo="text",
            showscale=True
        ))
        fig_heat.update_layout(
            title=dict(text="Buy Signal % by Category", font=dict(size=12, color="#94a3b8")),
            height=250,
            margin=dict(t=50, b=20, l=20, r=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8")
        )
        st.plotly_chart(fig_heat, width='stretch')
    else:
        st.info("Run a market scan to see sector heatmap.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ===== Agent Notifications =====
    with st.expander("🔔 Agent Notifications", expanded=False):
        notifications = st.session_state.agent_notifications
        if notifications:
            for n in reversed(notifications):
                icon = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}.get(n["kind"], "•")
                kind_class = f"notif-{n['kind']}"
                st.markdown(f"""
                <div class="notif-pill {kind_class}">
                  <span class="notif-icon">{icon}</span>
                  <span class="notif-message">{n['message']}</span>
                  <span class="notif-time">{n['timestamp']}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.markdown('<div class="empty-state"><span class="empty-state-icon">📭</span>No agent activity yet.</div>', unsafe_allow_html=True)

    # ===== Agent Activity =====
    with st.expander("🤖 Agent Activity", expanded=False):
        col_act1, col_act2 = st.columns(2)
        with col_act1:
            if st.session_state.get("scanner") and st.session_state.scanner and st.session_state.scanner.is_alive():
                st.success("🔄 Auto-scanning active")
            else:
                st.error("⏸ Auto-scanning stopped")
        with col_act2:
            auto_trade = engine.portfolio.get("auto_trade_enabled", False)
            st.info("Auto Trade: " + ("ON" if auto_trade else "OFF"))

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
        trades = engine.get_trade_history()
        st.markdown('<div class="section-subtitle">Recent Executions</div>', unsafe_allow_html=True)
        if trades:
            for t in trades[-3:]:
                side_color = "var(--success)" if t["type"] == "BUY" else "var(--danger)"
                st.markdown(f"""
                <div style="display: flex; justify-content: space-between; padding: 6px 0; font-size: 0.875rem; border-bottom: 1px solid var(--border);">
                  <span style="color: var(--text-secondary);">{t['type']}: {t['symbol']}</span>
                  <span style="color: {side_color}; font-weight: 600;">₹{t['price']}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("No executions yet")

        st.caption("Agent decisions are rule-based (RSI, EMA, MACD, ATR, volume + geopolitics)")
        st.caption("R:R ≥ 2:1 filter applied automatically")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ===== Latest Signals =====
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">📈 Latest Market Signals</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    if st.session_state.last_scan_results:
        results = st.session_state.last_scan_results

        # Signal distribution chart
        sig_counts = {}
        for r in results:
            s = r["signal"]
            sig_counts[s] = sig_counts.get(s, 0) + 1

        col_pie, col_table = st.columns([1, 2])

        with col_pie:
            if sig_counts:
                labels = list(sig_counts.keys())
                values = list(sig_counts.values())
                color_map = {
                    "BUY CANDIDATE": "#10b981", "WAIT": "#f59e0b",
                    "WATCH": "#eab308", "EXIT REVIEW": "#ef4444",
                    "DATA UNAVAILABLE": "#9ca3af"
                }
                pie_colors = [color_map.get(l, "#9ca3af") for l in labels]
                fig_pie = go.Figure(data=[go.Pie(
                    labels=labels, values=values,
                    marker=dict(colors=pie_colors, line=dict(color="#0f172a", width=2)),
                    textinfo="label+value",
                    hoverinfo="label+percent",
                    hole=0.4,
                    textfont=dict(size=11, color="#f1f5f9")
                )])
                fig_pie.update_layout(
                    title=dict(text="Signal Distribution", font=dict(size=12, color="#94a3b8")),
                    showlegend=False,
                    margin=dict(t=50, b=20, l=20, r=20),
                    height=280,
                    font=dict(size=11, color="#94a3b8"),
                    paper_bgcolor="rgba(0,0,0,0)"
                )
                st.plotly_chart(fig_pie, width='stretch')

        with col_table:
            signal_df = pd.DataFrame([{
                "Symbol": r["symbol"],
                "Category": r.get("category", ""),
                "Signal": r["signal"],
                "Price": r["price"],
                "RSI": r["rsi"],
                "Score": r["score"],
                "R:R": r.get("risk_reward_ratio", 0),
                "Strength": int(r.get("signal_strength", 0)),
                "Source": r["params_source"],
                "Auto": "✅" if r.get("auto_executed") else ("❌" if r.get("auto_executed") is False else "—")
            } for r in results])

            def highlight_signal(val):
                if val == "BUY CANDIDATE":
                    return "background-color: var(--success-bg); color: var(--success-text); font-weight: 700; border: 1px solid var(--success-border);"
                elif val == "EXIT REVIEW":
                    return "background-color: var(--danger-bg); color: var(--danger-text); font-weight: 700; border: 1px solid var(--danger-border);"
                elif val == "WATCH":
                    return "background-color: var(--warning-bg); color: var(--warning-text); font-weight: 700; border: 1px solid var(--warning-border);"
                else:
                    return "background-color: rgba(148, 163, 184, 0.15); color: var(--text-muted); font-weight: 700; border: 1px solid rgba(148, 163, 184, 0.3);"

            st.dataframe(signal_df.style.map(highlight_signal, subset=["Signal"]), width='stretch')

        # Per-symbol details
        for r in results:
            with st.expander(f"🔍 {r['symbol']} — {r['signal']}", expanded=False):
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    render_metric_card("Price", f"₹{r['price']}")
                    render_metric_card("RSI", str(r['rsi']))
                    render_metric_card("EMA20", str(r['ema20']))
                with col_b:
                    render_metric_card("EMA50", str(r['ema50']))
                    render_metric_card("ATR", str(r['atr']))
                    render_metric_card("Stop Loss", f"₹{r['stop_loss']}")
                with col_c:
                    render_metric_card("Support", f"₹{r['support']}")
                    render_metric_card("Resistance", f"₹{r['resistance']}")
                    render_metric_card("Score", str(r['score']))

                st.markdown('<div style="margin-top: 0.75rem;">', unsafe_allow_html=True)
                st.markdown('<strong style="color: var(--text-muted); font-size: 0.875rem;">Reasons:</strong>', unsafe_allow_html=True)
                for reason in r['reasons']:
                    st.write(f"• {reason}")
                st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Buy candidates quick trade
        buy_candidates = [r for r in results if r["signal"] == "BUY CANDIDATE"]
        if buy_candidates:
            st.markdown('<div class="section-header">', unsafe_allow_html=True)
            st.markdown('<div class="section-title">🟢 Buy Candidates - Quick Paper Trade</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
            for r in buy_candidates:
                with st.expander(f"{r['symbol']} - ₹{r['price']}", expanded=False):
                    st.markdown('<div class="glass-card padding-sm">', unsafe_allow_html=True)
                    st.write(f"**Reason:** {', '.join(r['reasons'])}")
                    st.write(f"**Stop Loss:** ₹{r['stop_loss']}")
                    st.caption(
                        f"Risk: ₹{r['price'] - r['stop_loss']:.2f}, "
                        f"Target: ₹{r['price'] + (r['price'] - r['stop_loss']) * r.get('risk_reward_ratio', 0):.2f} "
                        f"({r.get('risk_reward_ratio', 0):.1f}:1 ratio)"
                    )
                    st.progress(int(r.get("signal_strength", 0)) / 100.0,
                                text=f"Signal Strength: {int(r.get('signal_strength', 0))}/100")
                    if r.get("good_for_paper_trade"):
                        st.success("✅ Price/trend increased since last scan")
                    colb1, colb2 = st.columns(2)
                    with colb1:
                        buy_notes = st.text_input("Trade Notes (optional)", key=f"notes_buy_{r['symbol']}", placeholder="Why buying?")
                        if st.button(f"Paper Buy {r['symbol']}", key=f"buy_{r['symbol']}", type="primary", width='stretch'):
                            price = r['price']
                            debit = settings.get("auto_debit", AUTO_DEBIT_PER_STOCK)
                            qty = int(debit / price) if price > 0 else 0
                            if qty > 0 and engine.can_auto_buy(price)[0]:
                                if r.get("risk_reward_ratio", 0) < 2:
                                    st.error("R:R too low (< 2:1)")
                                else:
                                    ok, msg = engine.auto_buy(
                                        r['symbol'], price, r['stop_loss'],
                                        reason="Manual Quick Buy", notes=buy_notes
                                    )
                                    if ok:
                                        st.success(msg)
                                        push_notification(f"Manual Paper Buy: {r['symbol']} @ ₹{price}", kind="success")
                                        st.rerun()
                                    else:
                                        st.error(msg)
                            else:
                                st.error("Insufficient virtual cash")
                    with colb2:
                        if st.button(f"Skip {r['symbol']}", key=f"skip_{r['symbol']}", width='stretch'):
                            st.info("Skipped.")
                    st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="empty-state"><span class="empty-state-icon">📊</span>No scan results yet. Click "Run Market Analysis" or go to <strong>Run Analysis</strong>.</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # ===== Action Buttons =====
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button("🔄 RUN MARKET ANALYSIS NOW", type="primary", width='stretch'):
            with st.spinner("Scanning markets..."):
                results, geo = run_scan_cycle(auto_trade=False)
                st.success(f"Scan complete. Analyzed {len(results)} assets.")
                st.rerun()
    with col_b:
        if st.session_state.auto_scan_enabled:
            if st.button("⏹ STOP AUTO SCANNING", width='stretch'):
                stop_auto_scanner()
                st.success("Auto scanning stopped.")
                st.rerun()
        else:
            if st.button("▶ START AUTO SCANNING", width='stretch'):
                start_auto_scanner()
                st.success("Auto scanning started. Scans every hour during NSE market hours (09:15-15:30 IST).")
                st.rerun()
    with col_c:
        st.caption("Keep terminal open for background scanning.")

# ============================================================================
# WALLET
# ============================================================================
elif page == "Wallet":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("💰 Three-Wallet System")
    st.markdown('<div class="section-subtitle">Cash → Invested → Gains • Paper Trading Only</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    engine = st.session_state.engine
    settings = load_settings()

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Daily Auto Credit</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        contrib = st.number_input("Daily Contribution (₹)", min_value=0.0, value=float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)), step=100.0)
    with col2:
        if st.button("Add Today's Contribution Now", type="primary", width='stretch'):
            amt, msg = engine.add_daily_contribution(contrib)
            if amt > 0:
                settings["daily_contribution"] = contrib
                save_settings(settings)
                st.success(msg)
            else:
                st.info(msg)
            st.rerun()

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    wallets = engine.get_wallets()
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Wallet Balances</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    wc1, wc2, wc3, wc4 = st.columns(4)
    with wc1:
        render_metric_card("💰 Cash Wallet", f"₹{wallets['cash']:,.2f}", "", "Available for new investments")
    with wc2:
        render_metric_card("📈 Invested Wallet", f"₹{wallets['invested']:,.2f}", "accent", "Principal locked in positions")
    with wc3:
        pnl_class = "success" if wallets['gains'] >= 0 else "danger"
        render_metric_card("💎 Gains Wallet", f"₹{wallets['gains']:,.2f}", pnl_class, "Realized + Unrealized P&L")
    with wc4:
        render_metric_card("🏦 Total Portfolio", f"₹{wallets['total_portfolio']:,.2f}", "", "Cash + Invested + Gains")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # Auto trade toggle
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Auto Trade Settings</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    auto_trade = st.toggle("Enable Auto Buy (up to ₹500 per stock)", value=engine.portfolio.get("auto_trade_enabled", False))
    if auto_trade != engine.portfolio.get("auto_trade_enabled", False):
        engine.set_auto_trade(auto_trade)
        settings["auto_trade"] = auto_trade
        save_settings(settings)
        st.success(f"Auto trade {'enabled' if auto_trade else 'disabled'}.")
    st.caption("When enabled, the bot automatically debits up to ₹500 from Cash Wallet and buys on BUY CANDIDATE signals during scans.")

# ============================================================================
# RUN ANALYSIS
# ============================================================================
elif page == "Run Analysis":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("Market Analysis")
    st.markdown('</div>', unsafe_allow_html=True)

    watchlist = load_watchlist()
    geo = st.session_state.get("geo_data", refresh_geopolitics())
    st.info(f"🌍 Geopolitics Sentiment: {geo.get('sentiment', 'Neutral')} (Score: {geo.get('score', 0)})")

    if st.button("🔍 Scan All Watchlist Assets", type="primary", width='stretch'):
        settings = load_settings()
        best_params = None
        if settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT):
            best_params = load_best_params()

        all_results = []
        progress = st.progress(0)
        for i, item in enumerate(watchlist):
            symbol = item["symbol"]
            df = fetch_ohlcv(symbol, period="1mo", interval="1h")
            analysis = analyze_asset(symbol, df, geopolitics_score=geo.get("score", 0), params=best_params)
            analysis["category"] = item.get("category", "")
            all_results.append(analysis)
            progress.progress((i + 1) / len(watchlist))

        st.session_state.last_scan_results = all_results

        log_entry = {
            "timestamp": str(datetime.now(IST)),
            "market_status": get_market_status(),
            "geo_sentiment": geo.get("sentiment", "Neutral"),
            "results": all_results
        }
        logs = load_json(SIGNALS_LOG_FILE, [])
        logs.append(log_entry)
        if len(logs) > 100:
            logs = logs[-100:]
        save_json(SIGNALS_LOG_FILE, logs)

        st.success(f"Scanned {len(all_results)} assets.")

    if st.session_state.last_scan_results:
        for r in st.session_state.last_scan_results:
            with st.expander(f"{r['symbol']} - {r['signal']} ({r.get('category','')})", expanded=False):
                col1, col2, col3 = st.columns(3)
                with col1:
                    render_metric_card("Price", f"₹{r['price']}")
                    render_metric_card("RSI", str(r['rsi']))
                    render_metric_card("EMA20", str(r['ema20']))
                with col2:
                    render_metric_card("EMA50", str(r['ema50']))
                    render_metric_card("ATR", str(r['atr']))
                    render_metric_card("Stop Loss", f"₹{r['stop_loss']}")
                with col3:
                    render_metric_card("Support", f"₹{r['support']}")
                    render_metric_card("Resistance", f"₹{r['resistance']}")
                    render_metric_card("Score", str(r['score']))

                st.markdown('<div style="margin-top: 0.75rem;"><strong style="color: var(--text-muted); font-size: 0.875rem;">Reasons:</strong></div>', unsafe_allow_html=True)
                for reason in r['reasons']:
                    st.write(f"• {reason}")

# ============================================================================
# PORTFOLIO
# ============================================================================
elif page == "Portfolio":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Virtual Portfolio (Paper Trading)")
    st.markdown('</div>', unsafe_allow_html=True)

    engine = st.session_state.engine

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Open Positions</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    positions = engine.get_open_positions()
    if positions:
        current_prices = {}
        for symbol in positions:
            price = get_current_price(symbol)
            if price:
                current_prices[symbol] = price

        engine.update_position_prices(current_prices)
        wallets = engine.get_wallets()

        pos_data = []
        total_value = wallets['cash']
        for symbol, pos in positions.items():
            price = current_prices.get(symbol, pos["entry_price"])
            market_value = pos["quantity"] * price
            invested = pos.get("invested_amount", pos["quantity"] * pos["entry_price"])
            unrealized_pnl = market_value - invested
            total_value += market_value
            ts = pos.get("trailing_stop")
            if ts is not None and isinstance(ts, (int, float)):
                ts_badge = f"₹{ts} — {'✅ Above trailing stop' if price >= ts else '⚠️ Below trailing stop'}"
            else:
                ts_badge = "N/A — no trailing stop set"
            pos_data.append({
                "Symbol": symbol,
                "Qty": pos["quantity"],
                "Entry Price": f"₹{pos['entry_price']}",
                "Current Price": f"₹{price:.2f}",
                "Invested": f"₹{invested:,.2f}",
                "Current Value": f"₹{market_value:,.2f}",
                "Unrealized P&L": f"₹{unrealized_pnl:,.2f}",
                "Stop Loss": f"₹{pos.get('stop_loss', 'N/A')}",
                "Trailing Stop": ts_badge,
                "Status": pos.get("status", "OPEN")
            })
        st.dataframe(pd.DataFrame(pos_data), width='stretch')

        # Portfolio Equity Curve
        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Portfolio Equity Curve</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
        trades = engine.get_trade_history()
        if trades:
            running_capital = wallets['total_deposited']
            equity_points = []
            for t in trades:
                if t["type"] == "BUY":
                    running_capital -= t.get("total", 0) + t.get("txn_cost", 0)
                elif t["type"] == "SELL":
                    running_capital += t.get("total", 0) - t.get("txn_cost", 0)
                equity_points.append({
                    "date": t.get("date", ""),
                    "type": t["type"],
                    "symbol": t.get("symbol", ""),
                    "equity": round(running_capital, 2),
                    "pnl": t.get("pnl", 0) if t["type"] == "SELL" else 0
                })
            if equity_points:
                eq_df = pd.DataFrame(equity_points)
                fig_eq = go.Figure()
                fig_eq.add_trace(go.Scatter(
                    x=eq_df["date"], y=eq_df["equity"],
                    mode="lines+markers", name="Portfolio Equity",
                    line=dict(color="#10b981", width=3),
                    marker=dict(size=6, color="#38bdf8")
                ))
                fig_eq.update_layout(
                    title=dict(text="Running Portfolio Equity", font=dict(size=12, color="#94a3b8")),
                    xaxis_title="Trade Date",
                    yaxis_title="Equity (₹)",
                    height=350,
                    margin=dict(t=50, b=20, l=20, r=20),
                    hovermode="x unified",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8")
                )
                st.plotly_chart(fig_eq, width='stretch')

        col1, col2, col3 = st.columns(3)
        with col1:
            render_metric_card("Cash Wallet", f"₹{wallets['cash']:,.2f}")
        with col2:
            render_metric_card("Invested Wallet", f"₹{wallets['invested']:,.2f}", "accent")
        with col3:
            pnl_class = "success" if wallets['gains'] >= 0 else "danger"
            render_metric_card("Gains Wallet", f"₹{wallets['gains']:,.2f}", pnl_class)

        # Stop loss exits
        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Exit Review (Stop Loss Triggered)</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
        exit_candidates = []
        for symbol, pos in positions.items():
            price = current_prices.get(symbol)
            sl = pos.get("stop_loss")
            trailing_stop = pos.get("trailing_stop")
            exit_price = max(sl, trailing_stop) if (sl and trailing_stop) else (sl or trailing_stop)
            if price and exit_price and price <= exit_price:
                exit_candidates.append(symbol)
        if exit_candidates:
            st.warning(f"Stop loss hit: {', '.join(exit_candidates)}")
            for symbol in exit_candidates:
                if st.button(f"Exit {symbol}", key=f"exit_{symbol}", width='stretch'):
                    price = current_prices.get(symbol, positions[symbol]["entry_price"])
                    ok, msg = engine.sell_position(symbol, price=price, reason="Stop Loss Hit")
                    if ok:
                        st.success(msg)
                        push_notification(f"Sell: {symbol} @ ₹{price} (Stop Loss)", kind="warning")
                        st.rerun()
                    else:
                        st.error(msg)
        else:
            st.info("No stop-loss triggers at this time.")
    else:
        st.markdown('<div class="empty-state"><span class="empty-state-icon">📭</span>No open positions yet.</div>', unsafe_allow_html=True)

# ============================================================================
# TRADE HISTORY
# ============================================================================
elif page == "Trade History":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Agent Performance & Trade Journal")
    st.markdown('</div>', unsafe_allow_html=True)
    engine = st.session_state.engine
    analytics = engine.get_performance_analytics()
    decisions = engine.get_decision_log()
    trades = engine.get_trade_history()

    # Agent efficiency grade
    eff = analytics.get("efficiency_score", 0)
    if eff >= 70:
        grade_color = "success"
        grade = "A - Excellent"
    elif eff >= 50:
        grade_color = "warning"
        grade = "B - Good"
    elif eff >= 30:
        grade_color = "warning"
        grade = "C - Average"
    else:
        grade_color = "danger"
        grade = "D - Poor"

    if not trades:
        st.markdown('<div class="empty-state"><span class="empty-state-icon">📭</span>No trades yet. Start paper trading to build your journal.</div>', unsafe_allow_html=True)
    else:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            render_metric_card("Agent Efficiency", f"{analytics['efficiency_score']}/100", grade_color, grade)
        with col2:
            render_metric_card("Total Trades", str(analytics["total_trades"]), "", f"Open positions: {analytics['open_positions']}")
        with col3:
            wr_class = "success" if analytics["win_rate"] >= 50 else "danger"
            winning_trades = int(analytics["total_trades"] * analytics["win_rate"] / 100)
            losing_trades = analytics["total_trades"] - winning_trades
            render_metric_card("Win Rate", f"{analytics['win_rate']}%", wr_class, f"{winning_trades}W / {losing_trades}L")
        with col4:
            pnl_class = "success" if analytics["total_pnl"] >= 0 else "danger"
            render_metric_card("Net P&L", f"₹{analytics['net_profit']:,.2f}", pnl_class, f"Profit Factor: {analytics['profit_factor']:.2f}")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Monthly P&L Chart
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Monthly P&L</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        monthly_pnl = analytics.get("monthly_pnl", {})
        if monthly_pnl:
            months = sorted(monthly_pnl.keys())
            monthly_values = [monthly_pnl[m] for m in months]
            fig_monthly = go.Figure(data=[go.Bar(
                x=months,
                y=monthly_values,
                marker_color=['#22c55e' if v >= 0 else '#ef4444' for v in monthly_values],
                text=[f"₹{v:,.0f}" for v in monthly_values],
                textposition='auto'
            )])
            fig_monthly.update_layout(
                title="Monthly Realized P&L",
                xaxis_title="Month",
                yaxis_title="P&L (₹)",
                height=300,
                margin=dict(t=40, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#94a3b8")
            )
            st.plotly_chart(fig_monthly, width='stretch')
        else:
            st.info("No completed trades yet for monthly chart.")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Symbol Performance
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📋 Performance by Symbol</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        symbol_perf = analytics.get("symbol_performance", {})
        if symbol_perf:
            sym_data = []
            for sym, s in sorted(symbol_perf.items(), key=lambda x: x[1]["total_pnl"], reverse=True):
                sym_data.append({
                    "Symbol": sym,
                    "Trades": s["trades"],
                    "Win Rate %": f"{s['win_rate']:.1f}%",
                    "Total P&L": f"₹{s['total_pnl']:,.2f}",
                    "Avg P&L": f"₹{s['avg_pnl']:,.2f}",
                })
            st.dataframe(pd.DataFrame(sym_data), width='stretch')
        else:
            st.info("No symbol data available.")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Risk Metrics
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">⚠️ Risk Metrics</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        risk_col1, risk_col2, risk_col3, risk_col4 = st.columns(4)
        with risk_col1:
            render_metric_card("Max Win", f"₹{analytics['max_win']:,.2f}", "success", "Best single trade")
        with risk_col2:
            render_metric_card("Max Loss", f"₹{analytics['max_loss']:,.2f}", "danger", "Worst single trade")
        with risk_col3:
            render_metric_card("Avg Win", f"₹{analytics['avg_win']:,.2f}", "success", "Average winning trade")
        with risk_col4:
            render_metric_card("Avg Loss", f"₹{analytics['avg_loss']:,.2f}", "danger", "Average losing trade")

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Decision Log
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">🧠 Decision Log — Why Each Trade Was Taken</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
        st.caption("See exactly what indicators triggered each trade. Review weekly to improve signal quality.")

        if decisions:
            for i, d in enumerate(decisions[::-1]):
                actual_idx = len(trades) - 1 - i
                pnl_val = d.get("pnl", 0)
                pnl_color = "var(--success)" if pnl_val > 0 else ("var(--danger)" if pnl_val < 0 else "var(--text-muted)")

                sc = d.get("signal_context", {})
                ec = d.get("exit_context", {})

                with st.expander(f"{d['type']} {d['symbol']} @ ₹{d['price']} - {d.get('date', '')[:10]}", expanded=False):
                    col_d1, col_d2 = st.columns([5, 1])
                    with col_d1:
                        st.markdown(f"""
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Type:</span> <b>{d['type']}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Price:</span> <b>₹{d['price']}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Qty:</span> <b>{d.get('quantity', 'N/A')}</b> &nbsp;
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Date:</span> <b>{d.get('date', '')[:10]}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">Reason:</span> <b>{d.get('reason', 'N/A')}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem;">
                            <span style="color: var(--text-muted); font-size: 0.875rem;">P&L:</span> <b style="color: {pnl_color};">₹{pnl_val:,.2f}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem; font-size: 0.85rem; color: var(--text-muted);">
                            <b>Signal Context:</b> RSI={sc.get('rsi','N/A')} | EMA20={sc.get('ema20','N/A')} | EMA50={sc.get('ema50','N/A')} | MACD={sc.get('macd_signal','N/A')} | Volume={sc.get('volume_confirmed','N/A')} | Geo Score={sc.get('geo_score','N/A')}
                        </div>
                        """, unsafe_allow_html=True)

                        existing_notes = d.get("notes", "")
                        new_notes = st.text_area(
                            "Trade Notes",
                            value=existing_notes,
                            key=f"journal_notes_{actual_idx}",
                            placeholder="Why did you take this trade? What was your thesis? What did you learn?",
                            height=80,
                            label_visibility="collapsed"
                        )
                    with col_d2:
                        st.write("")
                        st.write("")
                        if st.button("💾 Save", key=f"save_journal_{actual_idx}", width='stretch', type="primary"):
                            ok, msg = engine.update_trade_notes(actual_idx, new_notes)
                            if ok:
                                st.success("Saved!")
                                st.rerun()
                            else:
                                st.error(msg)

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # CSV Export
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📥 Export Data</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            csv_trades = engine.export_trades_csv()
            st.download_button(
                label="📊 Download Trades CSV",
                data=csv_trades,
                file_name=f"aim_agent_trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                width='stretch'
            )
        with col_exp2:
            csv_positions = engine.export_positions_csv()
            st.download_button(
                label="📈 Download Positions CSV",
                data=csv_positions,
                file_name=f"aim_agent_positions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                width='stretch'
            )
elif page == "Watchlist":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📋 Manage Watchlist")
    st.markdown('<div class="section-subtitle">Add NSE stocks, ETFs, Gold ETFs, penny stocks, crypto, or US stocks. Symbols must match yfinance format.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    watchlist = load_watchlist()

    with st.form("add_watchlist_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            new_symbol = st.text_input("Symbol (e.g., RELIANCE.NS, BTC-USD, AAPL)")
        with col2:
            new_name = st.text_input("Name")
        with col3:
            new_cat = st.selectbox("Category", ["Large Cap", "ETF", "Gold ETF", "Penny/Small Cap", "Cryptocurrency", "US Large Cap"])
        submitted = st.form_submit_button("Add to Watchlist", type="primary", width='stretch')
        if submitted and new_symbol:
            if any(w["symbol"] == new_symbol.upper() for w in watchlist):
                st.error("Symbol already exists")
            else:
                watchlist.append({"symbol": new_symbol.upper(), "name": new_name, "category": new_cat})
                save_watchlist(watchlist)
                st.success(f"Added {new_symbol.upper()}")
                st.rerun()

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Current Watchlist</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    for i, item in enumerate(watchlist):
        col1, col2, col3, col4 = st.columns([3, 2, 2, 1])
        with col1:
            st.markdown(f"**{item['symbol']}** - {item.get('name', '')}")
        with col2:
            st.write(item.get('category', ''))
        with col3:
            if st.button(f"Remove", key=f"rem_{i}", width='stretch'):
                watchlist.pop(i)
                save_watchlist(watchlist)
                st.rerun()
        with col4:
            st.write("")

# ============================================================================
# GEOPOLITICS
# ============================================================================
elif page == "Geopolitics":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("🌍 Geopolitics Sentiment Analyzer")
    st.markdown('<div class="section-subtitle">Refreshes free RSS news headlines and combines with your manual sentiment before every market scan.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    geo = refresh_geopolitics()
    st.session_state.geo_data = geo

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        render_metric_card("Current Sentiment", geo.get("sentiment", "Neutral"))
        render_metric_card("Sentiment Score", f"{geo.get('score', 0)} / 10")
        st.markdown('</div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.write(f"Last Refresh: {geo.get('last_refresh', 'N/A')[:16]}")
        if st.button("🔄 Refresh Now", type="primary", width='stretch'):
            geo = refresh_geopolitics()
            st.session_state.geo_data = geo
            st.success("Refreshed.")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Set Manual Sentiment</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    manual = st.selectbox("Your Geopolitical View", ["Neutral", "Bullish", "Bearish"], index=["Neutral", "Bullish", "Bearish"].index(geo.get("sentiment", "Neutral")))
    if st.button("Apply Manual Sentiment", type="primary", width='stretch'):
        set_manual_sentiment(manual)
        geo = refresh_geopolitics()
        st.session_state.geo_data = geo
        st.success(f"Manual sentiment set to {manual}.")
        st.rerun()

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Recent News Headlines (Free RSS)</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    if geo.get("headlines"):
        for h in geo["headlines"]:
            st.write(h)
    else:
        st.info("No headlines fetched. RSS feeds may be temporarily unavailable. Using manual sentiment.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Geopolitics Reasons</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    for r in geo.get("reasons", []):
        st.write(f"• {r}")

# ============================================================================
# ANALYTICS (Performance by Symbol)
# ============================================================================
elif page == "Analytics":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📊 Performance Analytics")
    st.markdown('<div class="section-subtitle">Analyze your trading performance by symbol and category.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    engine = st.session_state.engine
    trades = engine.get_trade_history()

    if not trades:
        st.markdown('<div class="empty-state"><span class="empty-state-icon">📭</span>No trades yet. Start paper trading to see analytics.</div>', unsafe_allow_html=True)
    else:
        # Build symbol performance
        symbol_stats = {}
        for t in trades:
            if t["type"] != "SELL":
                continue
            sym = t["symbol"]
            if sym not in symbol_stats:
                symbol_stats[sym] = {"trades": 0, "wins": 0, "losses": 0, "total_pnl": 0.0}
            symbol_stats[sym]["trades"] += 1
            pnl = t.get("pnl", 0)
            symbol_stats[sym]["total_pnl"] += pnl
            if pnl > 0:
                symbol_stats[sym]["wins"] += 1
            elif pnl < 0:
                symbol_stats[sym]["losses"] += 1

        # Calculate win rates
        for sym in symbol_stats:
            s = symbol_stats[sym]
            s["win_rate"] = round((s["wins"] / s["trades"]) * 100, 1) if s["trades"] > 0 else 0
            s["avg_pnl"] = round(s["total_pnl"] / s["trades"], 2)

        # Sort by total P&L descending
        sorted_symbols = sorted(symbol_stats.items(), key=lambda x: x[1]["total_pnl"], reverse=True)

        # Summary metrics
        total_trades = sum(s["trades"] for s in symbol_stats.values())
        total_wins = sum(s["wins"] for s in symbol_stats.values())
        total_pnl_all = sum(s["total_pnl"] for s in symbol_stats.values())
        overall_win_rate = round((total_wins / total_trades) * 100, 1) if total_trades > 0 else 0

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            render_metric_card("Total Trades", str(total_trades))
        with col2:
            render_metric_card("Win Rate", f"{overall_win_rate}%", "success" if overall_win_rate >= 50 else "warning")
        with col3:
            render_metric_card("Total P&L", f"₹{total_pnl_all:,.2f}", "success" if total_pnl_all >= 0 else "danger")
        with col4:
            best_sym = sorted_symbols[0][0] if sorted_symbols else "—"
            render_metric_card("Best Symbol", best_sym)

        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

        # Performance table
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Symbol Performance Breakdown</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        perf_data = []
        for sym, stats in sorted_symbols:
            perf_data.append({
                "Symbol": sym,
                "Trades": stats["trades"],
                "Wins": stats["wins"],
                "Losses": stats["losses"],
                "Win Rate %": stats["win_rate"],
                "Total P&L": f"₹{stats['total_pnl']:,.2f}",
                "Avg P&L": f"₹{stats['avg_pnl']:,.2f}"
            })
        st.dataframe(pd.DataFrame(perf_data), width='stretch')

        # Win rate bar chart
        st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="section-header">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Win Rate by Symbol</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        chart_data = pd.DataFrame([
            {"Symbol": sym, "Win Rate": stats["win_rate"]}
            for sym, stats in sorted_symbols
        ]).sort_values("Win Rate", ascending=True)

        fig_bar = go.Figure(data=[go.Bar(
            x=chart_data["Win Rate"],
            y=chart_data["Symbol"],
            orientation='h',
            marker_color=['#22c55e' if x >= 50 else '#ef4444' for x in chart_data["Win Rate"]],
            text=[f"{x}%" for x in chart_data["Win Rate"]],
            textposition='auto'
        )])
        fig_bar.update_layout(
            title=dict(text="Win Rate % by Symbol", font=dict(size=12, color="#94a3b8")),
            height=400,
            margin=dict(t=50, b=20, l=100, r=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8"),
            xaxis=dict(title="Win Rate %", range=[0, 100])
        )
        st.plotly_chart(fig_bar, width='stretch')

# ============================================================================
# BACKTEST
# ============================================================================
elif page == "Backtest":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📈 Historical Backtest")
    st.markdown('<div class="section-subtitle">Test your signal logic on old performance data before trusting it.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    watchlist = load_watchlist()
    symbols = [w["symbol"] for w in watchlist]

    col1, col2 = st.columns(2)
    with col1:
        bt_symbol = st.selectbox("Select Symbol", symbols)
    with col2:
        bt_capital = st.number_input("Initial Capital (₹)", min_value=1000, value=10000, step=1000)

    geo = st.session_state.get("geo_data", refresh_geopolitics())
    bt_geo = st.number_input("Geopolitics Score for Backtest (-10 to 10)", min_value=-10, max_value=10, value=int(geo.get("score", 0)))

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # Multi-strategy comparison
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">🔬 Multi-Strategy Comparison</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.caption("Compare multiple parameter sets side-by-side to find the best performing strategy.")

    comp_symbols = st.multiselect("Select Symbols for Comparison", symbols, default=[bt_symbol] if symbols else [])
    comp_strategies = st.multiselect(
        "Select Parameter Sets",
        ["Default", "Conservative", "Aggressive"],
        default=["Default", "Conservative"]
    )

    if st.button("🚀 Run Backtest Comparison", type="primary", width='stretch'):
        if not comp_symbols or not comp_strategies:
            st.error("Please select at least one symbol and one strategy.")
        else:
            all_results = []
            for sym in comp_symbols:
                for strat in comp_strategies:
                    # Map strategy names to param sets
                    if strat == "Default":
                        params = None
                    elif strat == "Conservative":
                        params = {
                            "rsi_oversold": 25, "rsi_overbought": 75,
                            "volume_ratio": 1.3, "atr_multiplier": 2.5,
                            "buy_threshold": 3, "geo_weight": 0, "rr_gate": 2.0
                        }
                    elif strat == "Aggressive":
                        params = {
                            "rsi_oversold": 35, "rsi_overbought": 65,
                            "volume_ratio": 1.1, "atr_multiplier": 1.5,
                            "buy_threshold": 2, "geo_weight": 1, "rr_gate": 1.5
                        }
                    else:
                        params = None

                    result = run_backtest(sym, period="6mo", initial_capital=bt_capital, geo_score=bt_geo, params=params)
                    if result:
                        result["symbol"] = sym
                        result["strategy"] = strat
                        all_results.append(result)

            if all_results:
                st.success(f"Ran {len(all_results)} backtests.")
                # Summary table
                comp_data = []
                for r in all_results:
                    comp_data.append({
                        "Symbol": r["symbol"],
                        "Strategy": r["strategy"],
                        "Return %": r["total_return_percent"],
                        "Win Rate %": r["win_rate_percent"],
                        "Max DD %": r["max_drawdown_percent"],
                        "Trades": r["total_trades"]
                    })
                st.dataframe(pd.DataFrame(comp_data), width='stretch')

                # Equity curves comparison
                st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
                st.markdown('<div class="section-header">', unsafe_allow_html=True)
                st.markdown('<div class="section-title">Equity Curves Comparison</div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

                fig_comp = go.Figure()
                for r in all_results:
                    if r.get("equity_curve"):
                        eq_df = pd.DataFrame(r["equity_curve"])
                        fig_comp.add_trace(go.Scatter(
                            x=eq_df['date'], y=eq_df['equity'],
                            mode='lines',
                            name=f"{r['symbol']} - {r['strategy']}",
                            line=dict(width=2)
                        ))
                fig_comp.update_layout(
                    title=dict(text="Strategy Comparison - Equity Curves", font=dict(size=12, color="#94a3b8")),
                    xaxis_title="Date",
                    yaxis_title="Equity (₹)",
                    height=400,
                    margin=dict(t=50, b=20, l=20, r=20),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig_comp, width='stretch')

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    # Single backtest (original)
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Single Symbol Backtest</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    if st.button("🚀 Run Single Backtest", type="primary", width='stretch'):
        with st.spinner(f"Running backtest on {bt_symbol}..."):
            result = run_backtest(bt_symbol, period="6mo", initial_capital=bt_capital, geo_score=bt_geo)
        if result:
            st.success("Backtest complete.")
            bc1, bc2, bc3, bc4 = st.columns(4)
            with bc1:
                render_metric_card("Initial Capital", f"₹{result['initial_capital']:,.2f}")
            with bc2:
                render_metric_card("Final Capital", f"₹{result['final_capital']:,.2f}", "accent")
            with bc3:
                ret_class = "success" if result['total_return_percent'] >= 0 else "danger"
                render_metric_card("Total Return", f"{result['total_return_percent']}%", ret_class)
            with bc4:
                render_metric_card("Max Drawdown", f"{result['max_drawdown_percent']}%", "danger")

            colx, coly = st.columns(2)
            with colx:
                st.metric("Total Trades", result['total_trades'])
            with coly:
                st.metric("Win Rate", f"{result['win_rate_percent']}%")

            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.markdown('<div class="section-header">', unsafe_allow_html=True)
            st.markdown('<div class="section-title">Equity Curve</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
            if result['equity_curve']:
                eq_df = pd.DataFrame(result['equity_curve'])
                fig_bt = go.Figure()
                fig_bt.add_trace(go.Scatter(x=eq_df['date'], y=eq_df['equity'], mode='lines', name='Equity',
                                           line=dict(color="#38bdf8", width=3)))
                fig_bt.update_layout(
                    title=dict(text=f"{bt_symbol} Equity Curve", font=dict(size=12, color="#94a3b8")),
                    xaxis_title="Date",
                    yaxis_title="Equity (₹)",
                    height=350,
                    margin=dict(t=50, b=20, l=20, r=20),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8")
                )
                st.plotly_chart(fig_bt, width='stretch')

            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.markdown('<div class="section-header">', unsafe_allow_html=True)
            st.markdown('<div class="section-title">Trade History</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
            if result['trades']:
                st.dataframe(pd.DataFrame(result['trades']), width='stretch')
            else:
                st.info("No trades generated in backtest period.")
        else:
            st.error("Insufficient historical data for backtest.")

# ============================================================================
# TELEGRAM RECIPIENTS
# ============================================================================
elif page == "Telegram Recipients":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("📱 Manage Notification Recipients")
    st.markdown('<div class="section-subtitle">Only approved Telegram Chat IDs will receive scan alerts. Phone numbers are NOT used.</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    recipients = load_recipients()

    with st.form("add_recipient_form"):
        chat_id = st.text_input("Telegram Chat ID (get it by messaging @userinfobot)")
        name = st.text_input("Display Name")
        if st.form_submit_button("Add Recipient", type="primary", width='stretch'):
            if chat_id:
                ok, msg = add_recipient(chat_id, name)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Approved Recipients</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    if recipients:
        for r in recipients:
            col1, col2, col3 = st.columns([3, 2, 1])
            with col1:
                st.write(f"{r.get('name', 'Unknown')} ({r.get('chat_id')})")
            with col2:
                status = "Active" if r.get("active", True) else "Inactive"
                st.write(status)
            with col3:
                if st.button("Toggle" if r.get("active", True) else "Activate", key=f"tog_{r.get('chat_id')}", width='stretch'):
                    toggle_recipient(r.get('chat_id'), not r.get("active", True))
                    st.rerun()
                if st.button("Remove", key=f"rem_rec_{r.get('chat_id')}", width='stretch'):
                    remove_recipient(r.get('chat_id'))
                    st.rerun()

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Test Notification</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    if st.button("Send Test Message to All Active Recipients", type="primary", width='stretch'):
        notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
        if not TELEGRAM_BOT_TOKEN:
            st.error("""
            ❌ **Telegram Bot Token not configured!**

            Please add your bot token:
            - **Streamlit Cloud**: Go to App Settings → Secrets → Add `TELEGRAM_BOT_TOKEN`
            - **Local**: Add `TELEGRAM_BOT_TOKEN=your_token` to your `.env` file

            Get your token from @BotFather on Telegram.
            """)
        else:
            results = notifier.send_to_all("🧪 Test message from AIM-Agent. Setup successful!")
            for res in results:
                if res["success"]:
                    st.success(f"✅ Sent to {res['name']}")
                else:
                    st.error(f"❌ Failed to {res['name']}: {res['message']}")

# ============================================================================
# SETTINGS
# ============================================================================
elif page == "Settings":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("⚙️ Settings")
    st.markdown('</div>', unsafe_allow_html=True)

    settings = load_settings()

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Risk Management</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    max_risk = st.number_input("Max Risk per Trade (%)", min_value=0.1, max_value=10.0, value=MAX_RISK_PER_TRADE_PERCENT, step=0.1)
    max_exposure = st.number_input("Max Portfolio Exposure per Position (%)", min_value=1.0, max_value=100.0, value=MAX_PORTFOLIO_EXPOSURE_PERCENT, step=1.0)
    auto_debit = st.slider("Auto Debit per Stock (₹)", min_value=100.0, max_value=500.0, value=float(settings.get("auto_debit", AUTO_DEBIT_PER_STOCK)), step=50.0)
    daily_contrib = st.number_input("Daily Contribution (₹)", min_value=0.0, max_value=100000.0, value=float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)), step=100.0)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Auto Trade Controls</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    auto_trade_toggle = st.toggle(
        "Enable Auto Trade (up to ₹500 per stock)",
        value=st.session_state.engine.portfolio.get("auto_trade_enabled", False),
        help="When ON, agent auto-buys on BUY CANDIDATE signals during auto-scan"
    )

    require_backtest = settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT)
    backtest_exists = Path(BACKTEST_FILE).exists()

    if require_backtest and auto_trade_toggle and not st.session_state.engine.portfolio.get("auto_trade_enabled", False):
        if not backtest_exists:
            st.warning("⚠️ Backtest validation required: Run a backtest on the **Backtest** page before enabling Auto Trade.")
            auto_trade_toggle = False

    if auto_trade_toggle != st.session_state.engine.portfolio.get("auto_trade_enabled", False):
        st.session_state.engine.set_auto_trade(auto_trade_toggle)
        status = "enabled" if auto_trade_toggle else "disabled"
        st.success(f"Auto trade {status}.")
        st.rerun()

    if auto_trade_toggle:
        st.info("💡 Auto Trade will only execute on BUY CANDIDATE signals with R:R ≥ 2:1 and within daily limits.")

    auto_sell_toggle = st.toggle(
        "Auto Sell Stop-Losses",
        value=settings.get("auto_sell_stop_loss", AUTO_SELL_STOP_LOSS_DEFAULT),
        help="When ON, agent automatically sells positions that hit stop-loss or trailing stop during scans"
    )
    if auto_sell_toggle != settings.get("auto_sell_stop_loss", AUTO_SELL_STOP_LOSS_DEFAULT):
        settings["auto_sell_stop_loss"] = auto_sell_toggle
        save_settings(settings)
        st.success(f"Auto sell stop-loss {'enabled' if auto_sell_toggle else 'disabled'}.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Daily Circuit Breakers</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    col_dl, col_dp = st.columns(2)
    with col_dl:
        daily_loss_limit = st.number_input(
            "Daily Loss Limit (₹) - pause auto-trade if hit",
            min_value=0.0,
            value=float(settings.get("daily_loss_limit", DAILY_LOSS_LIMIT_DEFAULT)),
            step=100.0,
        )
    with col_dp:
        daily_profit_target = st.number_input(
            "Daily Profit Target (₹) - pause auto-trade if hit",
            min_value=0.0,
            value=float(settings.get("daily_profit_target", DAILY_PROFIT_TARGET_DEFAULT)),
            step=100.0,
        )

    if daily_loss_limit != float(settings.get("daily_loss_limit", DAILY_LOSS_LIMIT_DEFAULT)) or \
       daily_profit_target != float(settings.get("daily_profit_target", DAILY_PROFIT_TARGET_DEFAULT)):
        settings["daily_loss_limit"] = daily_loss_limit
        settings["daily_profit_target"] = daily_profit_target
        save_settings(settings)
        st.success("Daily limits updated.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Adaptive Learning</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    adaptive_enable = st.toggle("Enable Adaptive Auto-Tune", value=settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT), help="When ON, signal thresholds auto-tune from backtest results every retrain interval.")
    adaptive_retrain_days = st.number_input("Retrain Interval (days)", min_value=1, max_value=90, value=int(settings.get("adaptive_retrain_days", ADAPTIVE_RETRAIN_DAYS_DEFAULT)), step=1)
    st.caption("Adaptive mode re-runs parameter sweeps on historical data; best combo replaces hardcoded thresholds.")

    if st.button("Auto Tune Now", type="primary", width='stretch'):
        with st.spinner("Running parameter sweep..."):
            tuned = auto_tune(symbols=build_segment_items(5))
            if tuned:
                st.success(f"Auto-tuned params saved: {tuned}")
            else:
                st.warning("Insufficient trade data to auto-tune; keep defaults.")

    if st.button("Reset Adaptive State", width='stretch'):
        reset_adaptive()
        st.success("Adaptive state cleared (best params + tune log removed).")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Telegram Bot</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    token = st.text_input("Telegram Bot Token", value=TELEGRAM_BOT_TOKEN, type="password")
    st.caption("Create a bot via @BotFather on Telegram. Store token in .env file for persistence.")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Trading Behavior</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    auto_scan_toggle = st.toggle(
        "Enable Auto Scanning",
        value=st.session_state.auto_scan_enabled,
        help="When ON, agent scans markets every 15 minutes during NSE hours (09:15-15:30 IST)"
    )
    if auto_scan_toggle != st.session_state.auto_scan_enabled:
        if auto_scan_toggle:
            start_auto_scanner()
        else:
            stop_auto_scanner()
        st.rerun()

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">System Info</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="glass-card padding-sm">', unsafe_allow_html=True)
    st.write(f"Data Directory: `data/` (local JSON files only)")
    st.write(f"Market Data: Yahoo Finance (free, may be delayed)")
    st.write(f"Timezone: Asia/Kolkata (IST)")
    st.write(f"Market Hours: Mon-Fri 09:15 - 15:30 IST")
    st.write(f"Watchlist Segments: {', '.join(SEGMENT_SYMBOLS.keys())}")
    st.write("")
    st.write(f"**Telegram Token Source:**", unsafe_allow_html=True)
    import os as _os
    import streamlit as _st
    token_source = "Not configured"
    try:
        if _st.secrets.get("TELEGRAM_BOT_TOKEN"):
            token_source = "Streamlit Cloud Secrets ☁️"
    except Exception:
        pass
    if _os.getenv("TELEGRAM_BOT_TOKEN"):
        token_source = ".env file 📄"
    if TELEGRAM_BOT_TOKEN:
        token_source = f"✅ Configured ({token_source})"
    else:
        token_source = "❌ Not configured"
    st.write(token_source)
    st.markdown('</div>', unsafe_allow_html=True)

    if st.button("Save Settings", type="primary", width='stretch'):
        settings["daily_contribution"] = daily_contrib
        settings["auto_debit"] = auto_debit
        settings["adaptive_enable"] = adaptive_enable
        settings["adaptive_retrain_days"] = adaptive_retrain_days
        save_settings(settings)
        st.success("Settings saved locally.")

# ============================================================================
# INFO
# ============================================================================
elif page == "Info":
    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.title("ℹ️ About AIM-Agent")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">How It Works</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown("""
    AIM-Agent is a self-hosted, local-first market intelligence and paper-trading agent for Indian markets (NSE).

    1. **Market Data**: Fetches live EOD data for NSE stocks, ETFs, Gold, Penny Stocks, Crypto, and US Stocks via Yahoo Finance (free).
    2. **Signal Engine**: Runs deterministic technical analysis (RSI, EMA, MACD, ATR, Support/Resistance) + volume confirmation.
    3. **Geopolitics Modifier**: Refreshes free RSS news headlines before every market scan; sentiment adjusts technical scores.
    4. **Signal Classification**: BUY CANDIDATE (≥3), WATCH (=2), WAIT (=1), EXIT REVIEW (≤-2), DATA UNAVAILABLE.
    5. **Risk:Reward Gate**: Only auto-buy if potential gain ≥ 2× risk (R:R ≥ 2:1).
    6. **Auto Trading**: If enabled, the agent debits up to ₹500 per stock from Cash Wallet and creates a position on BUY CANDIDATE signals.
    7. **3-Wallet System**: Cash (available), Invested (locked principal), Gains (realized + unrealized P&L).
    8. **Trailing Stop-Loss**: Each position carries a trailing stop initialized at entry stop-loss; automatically moves up as price rises (never down).
    9. **Auto Sell Stop-Loss**: Automatically sells positions that hit stop-loss or trailing stop during scans (toggle in Settings).
    10. **Daily Circuit Breakers**: Pause auto-trade when daily loss limit or profit target is hit.
    11. **Backtest Validation Gate**: Auto Trade cannot be enabled until a backtest is run.
    12. **Adaptive Auto-Tune**: Optional learning layer that re-runs parameter sweeps on historical backtest results.
    13. **Trade Journaling**: Add notes to every trade to document your thesis and review performance.
    14. **Performance Analytics**: Track win rate, avg P&L, and total P&L by symbol.
    15. **Export**: Download trades and positions as CSV for external analysis.
    """)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Execution Steps</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown("""
    1. Open `app.py` with Streamlit (`streamlit run app.py`).
    2. Review the **Dashboard** — wallets refresh with daily ₹1000 credit and geopolitics sentiment auto-refreshes.
    3. Go to **Run Analysis** to scan all market segments and see BUY CANDIDATE signals.
    4. On **Dashboard** → Buy Candidates, click "Paper Buy" for any candidate, or enable Auto Trade in **Settings**.
    5. Monitor positions on **Portfolio** — trailing stop status, unrealized P&L, equity curve.
    6. View **Trade History** for all BUY/SELL records, add trade notes, and export to CSV.
    7. Check **Analytics** for win rate by symbol and performance breakdown.
    8. Run **Backtest** with single or multi-strategy comparison.
    9. Configure risk limits in **Settings** (auto-debit ₹100–₹500 per stock, max exposure, daily contribution).
    """)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Agent Workflow — What Happens During Every Scan</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown("""
    Every time the agent runs (manually via **RUN MARKET ANALYSIS NOW** or automatically every 15 minutes during NSE market hours), it follows this exact sequence:

    ### Step 1: 🔄 Scan Every 15 Minutes (Market Hours Only)
    - Runs only Mon–Fri, 09:15–15:30 IST (NSE trading hours).
    - Scans all symbols in your watchlist: NSE stocks, ETFs, Gold ETFs, Penny/Small Caps, Crypto (BTC-USD, ETH-USD), and US Stocks (AAPL, TSLA, NVDA).
    - Fetches OHLCV data and calculates RSI, EMA, MACD, ATR, volume, support/resistance for each asset.

    ### Step 2: 🌍 Refresh Geopolitics Sentiment
    - Pulls free RSS news headlines from financial sources.
    - Combines them with your **manual Bullish / Bearish / Neutral** view (set on the Geopolitics page).
    - Produces a sentiment score from -10 to +10 that boosts or dampens technical signals for that scan cycle.

    ### Step 3: 🛡️ Auto-Sell Stop-Losses (Downside Protection)
    - Checks all open positions in your portfolio.
    - Automatically sells any position where current price ≤ stop-loss OR trailing stop.
    - Returns the funds to your **Cash Wallet**.
    - Sends a Telegram alert for every auto-sell.

    ### Step 4: 🚦 Check Daily Circuit Breakers
    - Calculates today's realized P&L from completed sell trades.
    - **Daily Loss Limit**: If today's realized P&L drops to or below -₹X (your set limit), auto-trading pauses for the rest of the day.
    - **Daily Profit Target**: If today's realized P&L reaches or exceeds ₹X (your target), auto-trading pauses for the rest of the day (locks in gains).
    - These prevent over-trading in choppy markets.

    ### Step 5: 📈 Auto-Buy on Qualified Signals (Paper Trading Only)
    - For every asset classified as **BUY CANDIDATE**:
      - Checks Risk:Reward ratio ≥ 2:1 (potential gain must be at least 2× the risk).
      - Checks available Cash Wallet balance.
      - Auto debits up to ₹500 per stock from Cash Wallet.
      - Creates a position with entry price, stop-loss, and a trailing stop initialized at the stop-loss level.
    - If Auto Trade is OFF, signals are still displayed but **no trades are executed** — you can manually paper buy from the Dashboard.

    ### Step 6: 📱 Send Telegram Alerts
    - Sends a complete scan summary to all your approved Telegram recipients.
    - Includes: market status, wallet balances (Cash / Invested / Gains), geopolitics sentiment, all BUY CANDIDATE signals, and any auto-sell stop-loss executions.
    - Instant alerts are also sent for auto-buys and stop-loss exits as they happen.

    ### ⚠️ Paper Trading Mode — Virtual Money Only
    - **No real money**, **no real brokerage**, **no real trades**.
    - Every debit and credit is virtual (₹500 daily credit, ₹500 max per stock auto-debit).
    - Use this to test and validate your signal logic before considering any real capital.
    """)

# ============================================================================
# FOOTER
# ============================================================================
st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem; padding: 1.5rem 0;">
  <p style="margin: 0;">Smart ₹500 Market Agent - Self-hosted, local-first, privacy-focused.</p>
  <p style="margin: 0.25rem 0 0 0;">Built with Python, Streamlit, Plotly & Telegram Bot API.</p>
  <p style="margin: 0.25rem 0 0 0;">No paid AI APIs. No external database. No login/signup.</p>
</div>
""", unsafe_allow_html=True)