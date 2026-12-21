"""
AIM-Agent - Streamlit Dashboard
No login, no signup, no external database. Everything local (JSON files).
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

from config import (
    IST, DEFAULT_WATCHLIST, DAILY_CONTRIBUTION_DEFAULT,
    WATCHLIST_FILE, PORTFOLIO_FILE, TRADES_FILE, RECIPIENTS_FILE,
    SETTINGS_FILE, SIGNALS_LOG_FILE, MARKET_CACHE_DIR,
    MAX_RISK_PER_TRADE_PERCENT, MAX_PORTFOLIO_EXPOSURE_PERCENT,
    STOP_LOSS_ATR_MULTIPLIER, SEGMENT_SYMBOLS, TELEGRAM_BOT_TOKEN, AUTO_DEBIT_PER_STOCK,
    AUTO_TRADE_ENABLED_DEFAULT, GEOPOLITICS_SENTIMENT_DEFAULT,
    ADAPTIVE_ENABLE_DEFAULT, ADAPTIVE_RETRAIN_DAYS_DEFAULT, ADAPTIVE_TUNE_LOG_FILE,
    load_settings, save_settings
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

st.set_page_config(
    page_title="AIM-Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- Custom CSS (Cohesive Dark Theme) ----------------
st.markdown("""
<style>
/* Hide Streamlit branding */
#MainMenu {visibility: hidden;}
footer {visibility: hidden}

/* Root palette: deep slate */
:root {
  --bg: #0f172a;
  --card: #1e293b;
  --card-hover: #2d3a52;
  --border: #334155;
  --text: #f1f5f9;
  --muted: #94a3b8;
  --accent: #38bdf8;
  --accent-hover: #0ea5e9;
  --success: #22c55e;
  --warning: #f59e0b;
  --danger: #ef4444;
}

.stApp {
  background: var(--bg);
  color: var(--text);
}

.block-container {
  padding-top: 1.5rem;
  padding-bottom: 2rem;
  max-width: 1400px;
}

/* Metric cards */
.stMetric {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
  transition: transform 0.2s ease, border-color 0.2s ease;
}
.stMetric:hover {
  transform: translateY(-2px);
  border-color: var(--accent);
  box-shadow: 0 8px 15px -3px rgba(0,0,0,0.4);
}
.stMetric > div { justify-content: center; }
.stMetric [data-testid="stMetricValue"] {
  font-size: 1.6rem; font-weight: 700; color: var(--accent);
}
.stMetric [data-testid="stMetricLabel"] {
  font-size: 0.8rem; color: var(--muted); font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.08em;
}

/* Headings */
h1, h2, h3 { color: var(--text); font-weight: 700; letter-spacing: -0.02em; }
h1 {
  border-bottom: 1px solid var(--border);
  padding-bottom: 0.5rem;
  margin-bottom: 1.5rem;
  font-size: 1.75rem;
}

/* Banners / alerts */
.stAlert { border-radius: 8px; border-left: 4px solid; }
div[data-baseweb="notification"] { color: var(--text); }

/* Dataframe */
.stDataFrame {
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
  background: var(--card);
}
.stDataFrame [data-testid="stTable"], .stDataFrame table {
  background: var(--card) !important;
  color: var(--text) !important;
}

/* Buttons */
.stButton > button {
  background: var(--accent);
  color: #ffffff;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  padding: 0.55rem 1rem;
  transition: all 0.2s ease;
  box-shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
}
.stButton > button:hover {
  background: var(--accent-hover);
  transform: translateY(-1px);
  box-shadow: 0 8px 15px -3px rgba(0,0,0,0.4);
}

/* Sidebar */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] label {
  color: var(--text) !important;
}
section[data-testid="stSidebar"] .stRadio > div {
  background: transparent;
}

/* Inputs */
.stTextInput input, .stNumberInput input, .stSelectbox select, .stTextArea textarea {
  background: var(--card);
  border: 1px solid var(--border);
  color: var(--text);
  border-radius: 8px;
}
.stTextInput input:focus, .stNumberInput input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.2);
}

/* Expanders */
.stExpander { border: 1px solid var(--border); border-radius: 10px; background: var(--card); margin-bottom: 0.75rem; }
.stExpander header { color: var(--text); font-weight: 600; }

/* Info cards */
.info-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1.5rem;
  margin-bottom: 1rem;
}

/* Badges */
.badge-buy { background: #064e3b; color: #bbf7d0; padding: 2px 8px; border-radius: 6px; font-size: 0.8rem; font-weight: 700; }
.badge-wait { background: #451a03; color: #fcd34d; padding: 2px 8px; border-radius: 6px; font-size: 0.8rem; font-weight: 700; }
.badge-exit { background: #450a0a; color: #fecaca; padding: 2px 8px; border-radius: 6px; font-size: 0.8rem; font-weight: 700; }
.badge-data { background: #334155; color: #cbd5e1; padding: 2px 8px; border-radius: 6px; font-size: 0.8rem; font-weight: 700; }

hr.divider { border: none; border-top: 1px solid var(--border); margin: 1.5rem 0; }

/* Progress bar */
.stProgress > div > div { background: linear-gradient(90deg, var(--accent), var(--success)); }

/* Caption / small text */
.caption { color: var(--muted); font-size: 0.8rem; }
</style>
""", unsafe_allow_html=True)

# ---------------- Session State ----------------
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

# ---------------- Helpers ----------------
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

def build_segment_items(top_n=15):
    """Build scan items from all configured segments, taking top_n per segment."""
    items = []
    for seg in ["Stocks", "ETF", "Gold", "Penny Stocks"]:
        for s in SEGMENT_SYMBOLS.get(seg, [])[:top_n]:
            items.append(s)
    return items

def run_scan_cycle(auto_trade=False, items=None):
    """Full scan: geopolitics refresh -> market scan -> signals -> optional auto buy."""
    # 1. Refresh geopolitics before market status
    geo = refresh_geopolitics()
    st.session_state.geo_data = geo
    geo_score = geo.get("score", 0)

    # 2. Adaptive layer: load best params if enabled; auto-tune when retrain due
    settings = load_settings()
    best_params = None
    if settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT):
        best_params = load_best_params()
        # Auto-tune if retrain due (no last_tune date or older than retrain_days)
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

    # Determine effective params and whether adaptive was used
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
    results = []

    for item in items:
        symbol = item["symbol"]
        df = fetch_ohlcv(symbol, period="1mo", interval="1h")
        analysis = analyze_asset(symbol, df, geopolitics_score=geo_score, params=best_params)
        
        # Attach effective params info for UI transparency
        analysis["params_source"] = params_source
        analysis["effective_rsi_oversold"] = effective_rsi_oversold
        analysis["effective_rsi_overbought"] = effective_rsi_overbought
        analysis["effective_volume_ratio"] = effective_volume_ratio
        analysis["effective_atr_multiplier"] = effective_atr_multiplier
        analysis["effective_buy_threshold"] = effective_buy_threshold
        analysis["effective_rr_gate"] = effective_rr_gate
        analysis["effective_geo_weight"] = effective_geo_weight
        analysis["category"] = item.get("category", "")

        # Price/trend review: good for paper trading if price increased or trend improved since last scan
        previous_results = {r["symbol"]: r for r in st.session_state.get("last_scan_results", [])}
        prev = previous_results.get(symbol)
        price_increased = False
        trend_improved = False
        if prev:
            prev_price = prev.get("price")
            if analysis["price"] and prev_price and analysis["price"] > prev_price:
                price_increased = True
            # Trend improved: signal strength higher than previous
            if int(analysis.get("signal_strength", 0)) > int(prev.get("signal_strength", 0)):
                trend_improved = True
        analysis["price_increased"] = price_increased
        analysis["trend_improved"] = trend_improved
        analysis["good_for_paper_trade"] = price_increased or trend_improved

        # Auto buy logic: if BUY CANDIDATE and auto trade enabled
        if auto_trade and engine.portfolio.get("auto_trade_enabled", False):
            if analysis["signal"] == "BUY CANDIDATE" and analysis["price"]:
                # R:R check: only auto buy if potential gain >= 2x risk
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
                    else:
                        analysis["auto_executed"] = False
                        analysis["auto_msg"] = msg

        results.append(analysis)

    # Save signals log
    log_entry = {
        "timestamp": str(datetime.now(IST)),
        "market_status": get_market_status(),
        "geo_sentiment": geo.get("sentiment", "Neutral"),
        "geo_score": geo.get("score", 0),
        "results": results
    }
    logs = load_json(SIGNALS_LOG_FILE, [])
    logs.append(log_entry)
    if len(logs) > 100:
        logs = logs[-100:]
    save_json(SIGNALS_LOG_FILE, logs)

    st.session_state.last_scan_results = results

    # Telegram notification
    notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
    if TELEGRAM_BOT_TOKEN:
        wallet = engine.get_wallets()
        msg = format_signal_message(results, wallet, geo, get_market_status())
        notifier.send_to_all(msg)

    return results, geo

# ---------------- Scanner Management ----------------
def start_auto_scanner():
    def callback():
        run_scan_cycle(auto_trade=True)
    scanner = AutoScanner(callback, interval_minutes=15)
    scanner.start()
    st.session_state.scanner = scanner
    st.session_state.auto_scan_enabled = True

def stop_auto_scanner():
    if st.session_state.scanner:
        st.session_state.scanner.stop()
    st.session_state.scanner = None
    st.session_state.auto_scan_enabled = False

# ---------------- Sidebar ----------------
st.sidebar.title("📊 AIM-Agent")
st.sidebar.markdown("**Local Only • No Login • No Database**")

page = st.sidebar.radio(
    "Navigate",
    ["Dashboard", "Wallet", "Run Analysis", "Portfolio", "Trade History",
     "Watchlist", "Geopolitics", "Backtest", "Telegram Recipients", "Settings", "Info"],
    index=0
)

market_status = get_market_status()
if market_status == "OPEN":
    st.sidebar.success(f"🇮🇳 NSE Market: {market_status}")
else:
    st.sidebar.error(f"🇮🇳 NSE Market: {market_status}")

st.sidebar.divider()

# ---------------- Dashboard ----------------
if page == "Dashboard":
    st.title("AIM-Agent")

    st.divider()

    engine = st.session_state.engine
    settings = load_settings()
    # Auto daily credit
    engine.add_daily_contribution()

    # --- 50% Main Content Area ---
    # Refresh geopolitics on dashboard load
    geo = refresh_geopolitics()
    st.session_state.geo_data = geo

    wallets = engine.get_wallets()

    # Wallet Cards (styled)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("💰 Cash Wallet", f"₹{wallets['cash']:,.2f}")
    with col2:
        st.metric("📈 Invested Wallet", f"₹{wallets['invested']:,.2f}")
    with col3:
        st.metric("💎 Gains Wallet", f"₹{wallets['gains']:,.2f}")
    with col4:
        st.metric("🏦 Total Deposited", f"₹{wallets['total_deposited']:,.2f}")

    st.divider()

    # Geopolitics banner
    st.subheader("🌍 Geopolitics Sentiment (Auto-Refreshed)")
    colg1, colg2 = st.columns([3, 1])
    with colg1:
        sentiment = geo.get("sentiment", "Neutral")
        score = geo.get("score", 0)
        color = "#28a745" if score >= 3 else ("#dc3545" if score <= -3 else "#ffc107")
        st.markdown(f"""
        <div class="info-card" style="border-left:5px solid {color}; background-color:{color}15;">
        <b>Sentiment:</b> {sentiment} &nbsp;|&nbsp; <b>Score:</b> {score}/10 &nbsp;|&nbsp;
        <b>Last Refresh:</b> {geo.get('last_refresh', 'N/A')[:16]}
        </div>
        """, unsafe_allow_html=True)
        if geo.get("reasons"):
            with st.expander("View Geopolitics Reasons"):
                for r in geo["reasons"]:
                    st.write(f"• {r}")
    with colg2:
        if st.button("🔄 Refresh Geopolitics Now"):
            geo = refresh_geopolitics()
            st.session_state.geo_data = geo
            st.success("Geopolitics refreshed.")
            st.rerun()

    st.divider()

    # --- Agent Activity Panel (right side) ---
    with st.expander("🤖 Agent Activity"):
        # Scanning status
        if st.session_state.get("scanner") and st.session_state.scanner and st.session_state.scanner.is_alive():
            st.info("🔄 Auto-scanning active")
            st.caption(f"Last scan: {st.session_state.get('last_scan_time', 'N/A')[:16]}")
        else:
            st.info("⏸ Auto-scanning stopped")
        
        # Auto-trade status
        auto_trade = engine.portfolio.get("auto_trade_enabled", False)
        st.toggle("Auto Trade", value=auto_trade, disabled=True)
        if auto_trade:
            st.success("Auto-trading enabled — up to ₹500 per stock on BUY CANDIDATE signals")
        else:
            st.info("Auto-trading disabled — manual decisions only")
        
        # Recent executions
        st.caption("**Recent Executions:**")
        trades = engine.get_trade_history()
        if trades:
            for t in trades[-3:]:  # show last 3
                side = "BUY" if t["type"] == "BUY" else "SELL"
                st.caption(f"{side}: {t['symbol']} @ ₹{t['price']} ({t['type']})")
        else:
            st.caption("No executions yet")
        
        st.divider()
        st.caption("Agent decisions are rule-based (RSI, EMA, MACD, ATR, volume + geopolitics)")
        st.caption("R:R ≥ 2:1 filter applied automatically")

    # --- 25% Right Panel (scan results + signals) ---
    # Latest Signals + Signal Distribution Chart
    st.subheader("📈 Latest Market Signals")
    if st.session_state.last_scan_results:
        results = st.session_state.last_scan_results

        # --- Signal distribution chart ---
        sig_counts = {}
        for r in results:
            s = r["signal"]
            sig_counts[s] = sig_counts.get(s, 0) + 1
        labels = list(sig_counts.keys())
        values = list(sig_counts.values())
        color_map = {
            "BUY CANDIDATE": "#10b981", "WAIT": "#f59e0b",
            "WATCH": "#eab308", "EXIT REVIEW": "#ef4444",
            "DATA UNAVAILABLE": "#9ca3af"
        }
        pie_colors = [color_map.get(l, "#9ca3af") for l in labels]
        fig = go.Figure(data=[go.Pie(
            labels=labels, values=values,
            marker=dict(colors=pie_colors, line=dict(color="#ffffff", width=2)),
            textinfo="label+value", hoverinfo="label+percent",
            hole=0.4
        )])
        fig.update_layout(
            title="Signal Distribution",
            showlegend=False,
            margin=dict(t=40, b=20, l=20, r=20),
            height=280,
            font=dict(size=12)
        )
        st.plotly_chart(fig, use_container_width=True)

        # --- Signal table ---
        with st.expander("📋 View Signal Details", expanded=False):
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
                    return "background-color: #064e3b; color: #bbf7d0; font-weight: 700; border-radius: 4px;"
                elif val == "EXIT REVIEW":
                    return "background-color: #450a0a; color: #fecaca; font-weight: 700; border-radius: 4px;"
                elif val == "WATCH":
                    return "background-color: #451a03; color: #fcd34d; font-weight: 700; border-radius: 4px;"
                else:
                    return "background-color: #334155; color: #cbd5e1; font-weight: 700; border-radius: 4px;"

            st.dataframe(signal_df.style.map(highlight_signal, subset=["Signal"]), use_container_width=True)

        # --- Per-symbol transparency details ---
        for r in results:
            with st.expander(f"🔍 {r['symbol']} — Thresholds & Execution"):
                st.write(
                    f"**Signal:** {r['signal']} | **Score:** {r.get('score', 0)} | "
                    f"**Strength:** {int(r.get('signal_strength', 0))}/100"
                )
                st.write(
                    f"**Thresholds** ({r['params_source']}): "
                    f"rsi_oversold={r.get('effective_rsi_oversold', 30)}, "
                    f"rsi_overbought={r.get('effective_rsi_overbought', 70)}, "
                    f"volume_ratio={r.get('effective_volume_ratio', 1.2)}, "
                    f"atr_multiplier={r.get('effective_atr_multiplier', 2.0)}, "
                    f"buy_threshold={r.get('effective_buy_threshold', 3)}, "
                    f"rr_gate={r.get('effective_rr_gate', 2.0)}, "
                    f"geo_weight={r.get('effective_geo_weight', 1)}"
                )
                st.write(
                    f"**R:R:** {r.get('risk_reward_ratio', 0)}:1 | "
                    f"Volume confirmed: {bool(r.get('volume_confirmed', False))}"
                )
                auto_state = r.get("auto_executed", None)
                if auto_state is True:
                    st.write(f"**Execution:** agent-initiated auto_buy — {r.get('auto_msg', 'executed')}")
                elif auto_state is False:
                    st.write(f"**Execution:** not executed — {r.get('auto_msg', 'auto_buy skipped')}")
                else:
                    st.write("**Execution:** manual (not auto)")
                st.write(f"**Reasons:** {', '.join(r.get('reasons', []))}")

        st.divider()

        # Buy candidates quick trade
        buy_candidates = [r for r in results if r["signal"] == "BUY CANDIDATE"]
        if buy_candidates:
            st.subheader("🟢 Buy Candidates - Quick Paper Trade")
            for r in buy_candidates:
                with st.expander(f"{r['symbol']} - ₹{r['price']}"):
                    st.write(f"**Reason:** {', '.join(r['reasons'])}")
                    st.write(f"**Stop Loss:** ₹{r['stop_loss']}")
                    st.caption(
                        f"Risk: ₹{r['price'] - r['stop_loss']:.2f}, "
                        f"Target: ₹{r['price'] + (r['price'] - r['stop_loss']) * r.get('risk_reward_ratio', 0):.2f} "
                        f"({r.get('risk_reward_ratio', 0):.1f}:1 ratio) — will auto-buy if approved"
                    )
                    st.progress(int(r.get("signal_strength", 0)) / 100.0,
                                text=f"Signal Strength: {int(r.get('signal_strength', 0))}/100")
                    if r.get("good_for_paper_trade"):
                        st.success("✅ Price/trend increased since last scan — good to go for paper trading")
                    colb1, colb2 = st.columns(2)
                    with colb1:
                        if st.button(f"Paper Buy {r['symbol']}", key=f"buy_{r['symbol']}"):
                            price = r['price']
                            debit = settings.get("auto_debit", AUTO_DEBIT_PER_STOCK)
                            qty = int(debit / price) if price > 0 else 0
                            if qty > 0 and engine.can_auto_buy(price)[0]:
                                # R:R check: only buy if potential gain >= 2x risk
                                if r.get("risk_reward_ratio", 0) < 2:
                                    st.error("R:R too low (< 2:1) — skipping this buy candidate")
                                else:
                                    ok, msg = engine.auto_buy(r['symbol'], price, r['stop_loss'], "Manual Quick Buy")
                                    if ok:
                                        st.success(msg)
                                        st.rerun()
                                    else:
                                        st.error(msg)
                            else:
                                st.error("Insufficient virtual cash")
                    with colb2:
                        if st.button(f"Skip {r['symbol']}", key=f"skip_{r['symbol']}"):
                            st.info("Skipped.")
    else:
        st.info("No scan results yet. Click 'Scan All Segments' or go to **Run Analysis**.")

    st.divider()

    # Action buttons
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button("🔄 RUN MARKET ANALYSIS NOW", type="primary", use_container_width=True):
            with st.spinner("Scanning NSE stocks, ETFs, Gold, Penny Stocks..."):
                results, geo = run_scan_cycle(auto_trade=False)
                st.success(f"Scan complete. Analyzed {len(results)} assets.")
                st.rerun()
    with col_b:
        if st.session_state.auto_scan_enabled:
            if st.button("⏹ STOP AUTO SCANNING", use_container_width=True):
                stop_auto_scanner()
                st.success("Auto scanning stopped.")
                st.rerun()
        else:
            if st.button("▶ START AUTO SCANNING", use_container_width=True):
                start_auto_scanner()
                st.success("Auto scanning started. Scans every 15 minutes during NSE market hours (09:15-15:30 IST).")
                st.rerun()
    with col_c:
        st.caption("Keep terminal open for background scanning.")

# ---------------- Wallet ----------------
elif page == "Wallet":
    st.title("💰 Three-Wallet System")
    st.caption("Cash → Invested → Gains. Paper trading only. No real money.")

    engine = st.session_state.engine
    settings = load_settings()

    # Daily credit
    st.subheader("Daily Auto Credit")
    col1, col2 = st.columns(2)
    with col1:
        contrib = st.number_input("Daily Contribution (₹)", min_value=0.0, value=float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)), step=100.0)
    with col2:
        if st.button("Add Today's Contribution Now"):
            amt, msg = engine.add_daily_contribution(contrib)
            if amt > 0:
                settings["daily_contribution"] = contrib
                save_settings(settings)
                st.success(msg)
            else:
                st.info(msg)
            st.rerun()

    st.divider()

    # Wallet display
    wallets = engine.get_wallets()
    st.subheader("Wallet Balances")
    wc1, wc2, wc3, wc4 = st.columns(4)
    with wc1:
        st.metric("💰 Cash Wallet", f"₹{wallets['cash']:,.2f}", help="Available cash for new investments")
    with wc2:
        st.metric("📈 Invested Wallet", f"₹{wallets['invested']:,.2f}", help="Principal locked in open positions")
    with wc3:
        st.metric("💎 Gains Wallet", f"₹{wallets['gains']:,.2f}", help="Realized + Unrealized P&L")
    with wc4:
        st.metric("🏦 Total Portfolio", f"₹{wallets['total_portfolio']:,.2f}", help="Cash + Invested + Gains")

    st.divider()

    # Auto trade toggle
    st.subheader("Auto Trade Settings")
    auto_trade = st.toggle("Enable Auto Buy (up to ₹500 per stock)", value=engine.portfolio.get("auto_trade_enabled", False))
    if auto_trade != engine.portfolio.get("auto_trade_enabled", False):
        engine.set_auto_trade(auto_trade)
        settings["auto_trade"] = auto_trade
        save_settings(settings)
        st.success(f"Auto trade {'enabled' if auto_trade else 'disabled'}.")
    st.caption("When enabled, the bot automatically debits up to ₹500 from Cash Wallet and buys on BUY CANDIDATE signals during scans.")

# ---------------- Run Analysis ----------------
elif page == "Run Analysis":
    st.title("Market Analysis")
    watchlist = load_watchlist()
    geo = st.session_state.get("geo_data", refresh_geopolitics())
    st.info(f"Geopolitics Sentiment: {geo.get('sentiment', 'Neutral')} (Score: {geo.get('score', 0)})")

    if st.button("🔍 Scan All Watchlist Assets"):
        all_results = []
        progress = st.progress(0)
        for i, item in enumerate(watchlist):
            symbol = item["symbol"]
            df = fetch_ohlcv(symbol, period="1mo", interval="1h")
            analysis = analyze_asset(symbol, df, geopolitics_score=geo.get("score", 0))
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
            with st.expander(f"{r['symbol']} - {r['signal']} ({r.get('category','')})"):
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Price", f"₹{r['price']}")
                    st.metric("RSI", r['rsi'])
                    st.metric("EMA20", r['ema20'])
                with col2:
                    st.metric("EMA50", r['ema50'])
                    st.metric("ATR", r['atr'])
                    st.metric("Stop Loss", f"₹{r['stop_loss']}")
                with col3:
                    st.metric("Support", f"₹{r['support']}")
                    st.metric("Resistance", f"₹{r['resistance']}")
                    st.metric("Score", r['score'])

                st.write("**Reasons:**")
                for reason in r['reasons']:
                    st.write(f"• {reason}")

# ---------------- Portfolio ----------------
elif page == "Portfolio":
    st.title("📊 Virtual Portfolio (Paper Trading)")

    engine = st.session_state.engine

    st.subheader("Open Positions")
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
        st.dataframe(pd.DataFrame(pos_data), use_container_width=True)

        # ---- Portfolio Equity Curve Chart ----
        st.divider()
        st.subheader("📊 Portfolio Equity Curve")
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
                eq_fig = go.Figure()
                eq_fig.add_trace(go.Scatter(
                    x=eq_df["date"], y=eq_df["equity"],
                    mode="lines+markers", name="Portfolio Equity",
                    line=dict(color="#10b981", width=3),
                    marker=dict(size=6)
                ))
                eq_fig.update_layout(
                    title="Running Portfolio Equity",
                    xaxis_title="Trade Date",
                    yaxis_title="Equity (₹)",
                    height=320,
                    margin=dict(t=40, b=20, l=20, r=20),
                    hovermode="x unified"
                )
                st.plotly_chart(eq_fig, use_container_width=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Cash Wallet", f"₹{wallets['cash']:,.2f}")
        with col2:
            st.metric("Invested Wallet", f"₹{wallets['invested']:,.2f}")
        with col3:
            st.metric("Gains Wallet", f"₹{wallets['gains']:,.2f}")

        # Stop loss exits
        st.subheader("Exit Review (Stop Loss Triggered)")
        exit_candidates = []
        for symbol, pos in positions.items():
            price = current_prices.get(symbol)
            sl = pos.get("stop_loss")
            if price and sl and price <= sl:
                exit_candidates.append(symbol)
        if exit_candidates:
            st.warning(f"Stop loss hit: {', '.join(exit_candidates)}")
            for symbol in exit_candidates:
                if st.button(f"Exit {symbol}", key=f"exit_{symbol}"):
                    price = current_prices.get(symbol, positions[symbol]["entry_price"])
                    ok, msg = engine.sell_position(symbol, price=price, reason="Stop Loss Hit")
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
        else:
            st.info("No stop-loss triggers at this time.")
    else:
        st.info("No open positions yet.")

# ---------------- Trade History ----------------
elif page == "Trade History":
    st.title("📜 Trade History")
    engine = st.session_state.engine
    trades = engine.get_trade_history()
    if trades:
        trades_df = pd.DataFrame(trades[::-1])
        st.dataframe(trades_df, use_container_width=True)
        total_pnl = sum(t.get("pnl", 0) for t in trades if t["type"] == "SELL")
        st.metric("Total Realized P&L", f"₹{total_pnl:,.2f}")
    else:
        st.info("No trades yet.")

# ---------------- Watchlist ----------------
elif page == "Watchlist":
    st.title("📋 Manage Watchlist")
    st.caption("Add NSE stocks, ETFs, Gold ETFs, or penny stocks. Symbols must end with .NS")

    watchlist = load_watchlist()

    with st.form("add_watchlist_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            new_symbol = st.text_input("Symbol (e.g., RELIANCE.NS)")
        with col2:
            new_name = st.text_input("Name")
        with col3:
            new_cat = st.selectbox("Category", ["Large Cap", "ETF", "Gold ETF", "Penny/Small Cap"])
        submitted = st.form_submit_button("Add to Watchlist")
        if submitted and new_symbol:
            if any(w["symbol"] == new_symbol.upper() for w in watchlist):
                st.error("Symbol already exists")
            else:
                watchlist.append({"symbol": new_symbol.upper(), "name": new_name, "category": new_cat})
                save_watchlist(watchlist)
                st.success(f"Added {new_symbol.upper()}")
                st.rerun()

    st.divider()
    st.subheader("Current Watchlist")
    for i, item in enumerate(watchlist):
        col1, col2, col3, col4 = st.columns([3, 2, 2, 1])
        with col1:
            st.write(f"**{item['symbol']}** - {item.get('name', '')}")
        with col2:
            st.write(item.get('category', ''))
        with col3:
            if st.button(f"Remove", key=f"rem_{i}"):
                watchlist.pop(i)
                save_watchlist(watchlist)
                st.rerun()
        with col4:
            st.write("")

# ---------------- Geopolitics ----------------
elif page == "Geopolitics":
    st.title("🌍 Geopolitics Sentiment Analyzer")
    st.caption("Refreshes free RSS news headlines and combines with your manual sentiment before every market scan.")

    geo = refresh_geopolitics()
    st.session_state.geo_data = geo

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Current Sentiment", geo.get("sentiment", "Neutral"))
        st.metric("Sentiment Score", f"{geo.get('score', 0)} / 10")
    with col2:
        st.write(f"Last Refresh: {geo.get('last_refresh', 'N/A')[:16]}")
        if st.button("🔄 Refresh Now"):
            geo = refresh_geopolitics()
            st.session_state.geo_data = geo
            st.success("Refreshed.")
            st.rerun()

    st.divider()

    st.subheader("Set Manual Sentiment")
    manual = st.selectbox("Your Geopolitical View", ["Neutral", "Bullish", "Bearish"], index=["Neutral", "Bullish", "Bearish"].index(geo.get("sentiment", "Neutral")))
    if st.button("Apply Manual Sentiment"):
        set_manual_sentiment(manual)
        geo = refresh_geopolitics()
        st.session_state.geo_data = geo
        st.success(f"Manual sentiment set to {manual}.")
        st.rerun()

    st.divider()

    st.subheader("Recent News Headlines (Free RSS)")
    if geo.get("headlines"):
        for h in geo["headlines"]:
            st.write(h)
    else:
        st.info("No headlines fetched. RSS feeds may be temporarily unavailable. Using manual sentiment.")

    st.divider()

    st.subheader("Geopolitics Reasons")
    for r in geo.get("reasons", []):
        st.write(f"• {r}")

# ---------------- Backtest ----------------
elif page == "Backtest":
    st.title("📈 Historical Backtest")
    st.caption("Test your signal logic on old performance data before trusting it.")

    watchlist = load_watchlist()
    symbols = [w["symbol"] for w in watchlist]

    col1, col2 = st.columns(2)
    with col1:
        bt_symbol = st.selectbox("Select Symbol", symbols)
    with col2:
        bt_capital = st.number_input("Initial Capital (₹)", min_value=1000, value=10000, step=1000)

    geo = st.session_state.get("geo_data", refresh_geopolitics())
    bt_geo = st.number_input("Geopolitics Score for Backtest (-10 to 10)", min_value=-10, max_value=10, value=int(geo.get("score", 0)))

    if st.button("🚀 Run Backtest"):
        with st.spinner(f"Running backtest on {bt_symbol}..."):
            result = run_backtest(bt_symbol, period="6mo", initial_capital=bt_capital, geo_score=bt_geo)
        if result:
            st.success("Backtest complete.")
            bc1, bc2, bc3, bc4 = st.columns(4)
            with bc1:
                st.metric("Initial Capital", f"₹{result['initial_capital']:,.2f}")
            with bc2:
                st.metric("Final Capital", f"₹{result['final_capital']:,.2f}")
            with bc3:
                st.metric("Total Return", f"{result['total_return_percent']}%")
            with bc4:
                st.metric("Max Drawdown", f"{result['max_drawdown_percent']}%")

            colx, coly = st.columns(2)
            with colx:
                st.metric("Total Trades", result['total_trades'])
            with coly:
                st.metric("Win Rate", f"{result['win_rate_percent']}%")

            st.subheader("Equity Curve")
            if result['equity_curve']:
                eq_df = pd.DataFrame(result['equity_curve'])
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=eq_df['date'], y=eq_df['equity'], mode='lines', name='Equity'))
                fig.update_layout(title=f"{bt_symbol} Equity Curve", xaxis_title="Date", yaxis_title="Equity (₹)")
                st.plotly_chart(fig, use_container_width=True)

            st.subheader("Trade History")
            if result['trades']:
                st.dataframe(pd.DataFrame(result['trades']), use_container_width=True)
            else:
                st.info("No trades generated in backtest period.")
        else:
            st.error("Insufficient historical data for backtest.")

# ---------------- Telegram Recipients ----------------
elif page == "Telegram Recipients":
    st.title("📱 Manage Notification Recipients")
    st.caption("Only approved Telegram Chat IDs will receive scan alerts. Phone numbers are NOT used.")

    recipients = load_recipients()

    with st.form("add_recipient_form"):
        chat_id = st.text_input("Telegram Chat ID (get it by messaging @userinfobot)")
        name = st.text_input("Display Name")
        if st.form_submit_button("Add Recipient"):
            if chat_id:
                ok, msg = add_recipient(chat_id, name)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.divider()

    st.subheader("Approved Recipients")
    if recipients:
        for r in recipients:
            col1, col2, col3 = st.columns([3, 2, 1])
            with col1:
                st.write(f"{r.get('name', 'Unknown')} ({r.get('chat_id')})")
            with col2:
                status = "Active" if r.get("active", True) else "Inactive"
                st.write(status)
            with col3:
                if st.button("Toggle" if r.get("active", True) else "Activate", key=f"tog_{r.get('chat_id')}"):
                    toggle_recipient(r.get('chat_id'), not r.get("active", True))
                    st.rerun()
                if st.button("Remove", key=f"rem_rec_{r.get('chat_id')}"):
                    remove_recipient(r.get('chat_id'))
                    st.rerun()

    st.divider()

    st.subheader("Test Notification")
    if st.button("Send Test Message to All Active Recipients"):
        notifier = TelegramNotifier(TELEGRAM_BOT_TOKEN)
        if not TELEGRAM_BOT_TOKEN:
            st.error("Telegram Bot Token not configured in .env file")
        else:
            results = notifier.send_to_all("🧪 Test message from AIM-Agent. Setup successful!")
            for res in results:
                if res["success"]:
                    st.success(f"Sent to {res['name']}")
                else:
                    st.error(f"Failed to {res['name']}: {res['message']}")

# ---------------- Settings ----------------
elif page == "Settings":
    st.title("⚙️ Settings")
    settings = load_settings()

    st.subheader("Risk Management")
    max_risk = st.number_input("Max Risk per Trade (%)", min_value=0.1, max_value=10.0, value=MAX_RISK_PER_TRADE_PERCENT, step=0.1)
    max_exposure = st.number_input("Max Portfolio Exposure per Position (%)", min_value=1.0, max_value=100.0, value=MAX_PORTFOLIO_EXPOSURE_PERCENT, step=1.0)
    auto_debit = st.slider("Auto Debit per Stock (₹)", min_value=100.0, max_value=500.0, value=min(max(float(settings.get("auto_debit", AUTO_DEBIT_PER_STOCK)), 100.0), 500.0), step=50.0)
    daily_contrib = st.number_input("Daily Contribution (₹)", min_value=0.0, max_value=100000.0, value=float(settings.get("daily_contribution", DAILY_CONTRIBUTION_DEFAULT)), step=100.0)

    st.subheader("Adaptive Learning")
    adaptive_enable = st.toggle("Enable Adaptive Auto-Tune", value=settings.get("adaptive_enable", ADAPTIVE_ENABLE_DEFAULT), help="When ON, signal thresholds auto-tune from backtest results every retrain interval.")
    adaptive_retrain_days = st.number_input("Retrain Interval (days)", min_value=1, max_value=90, value=int(settings.get("adaptive_retrain_days", ADAPTIVE_RETRAIN_DAYS_DEFAULT)), step=1)
    st.caption("Adaptive mode re-runs parameter sweeps on historical data; best combo replaces hardcoded thresholds.")

    if st.button("Auto Tune Now"):
        with st.spinner("Running parameter sweep..."):
            tuned = auto_tune(symbols=build_segment_items(5))
            if tuned:
                st.success(f"Auto-tuned params saved: {tuned}")
            else:
                st.warning("Insufficient trade data to auto-tune; keep defaults.")

    if st.button("Reset Adaptive State"):
        reset_adaptive()
        st.success("Adaptive state cleared (best params + tune log removed).")

    st.subheader("Telegram Bot")
    token = st.text_input("Telegram Bot Token", value=TELEGRAM_BOT_TOKEN, type="password")
    st.caption("Create a bot via @BotFather on Telegram. Store token in .env file for persistence.")

    st.subheader("System Info")
    st.write(f"Data Directory: `data/` (local JSON files only)")
    st.write(f"Market Data: Yahoo Finance (free, may be delayed)")
    st.write(f"Timezone: Asia/Kolkata (IST)")
    st.write(f"Market Hours: Mon-Fri 09:15 - 15:30 IST")

    if st.button("Save Settings"):
        settings["daily_contribution"] = daily_contrib
        settings["auto_debit"] = auto_debit
        settings["adaptive_enable"] = adaptive_enable
        settings["adaptive_retrain_days"] = adaptive_retrain_days
        save_settings(settings)
        st.success("Settings saved locally.")

# ---------------- Info ----------------
elif page == "Info":
    st.title("ℹ️ About AIM-Agent")

    st.subheader("How It Works")
    st.markdown("""
    AIM-Agent is a self-hosted, local-first market intelligence and paper-trading agent for Indian markets (NSE).
    
    1. **Market Data**: Fetches live EOD data for NSE stocks, ETFs, Gold, and Penny Stocks via Yahoo Finance (free).
    2. **Signal Engine**: Runs deterministic technical analysis (RSI, EMA, MACD, ATR, Support/Resistance) + volume confirmation.
    3. **Geopolitics Modifier**: Refreshes free RSS news headlines before every market scan; sentiment adjusts technical scores.
    4. **Signal Classification**: BUY CANDIDATE (≥3), WATCH (=2), WAIT (=1), EXIT REVIEW (≤-2), DATA UNAVAILABLE.
    5. **Risk:Reward Gate**: Only auto-buy if potential gain ≥ 2× risk (R:R ≥ 2:1).
    6. **Auto Trading**: If enabled, the agent debits up to ₹500 per stock from Cash Wallet and creates a position on BUY CANDIDATE signals.
    7. **3-Wallet System**: Cash (available), Invested (locked principal), Gains (realized + unrealized P&L).
    8. **Trailing Stop-Loss**: Each position carries a trailing stop initialized at entry stop-loss; moves up only if price rises.
    9. **Adaptive Auto-Tune**: Optional learning layer that re-runs parameter sweeps (RSI bands, volume ratio, ATR multiplier, buy threshold, R:R gate) on historical backtest results and applies the best-performing combo as live thresholds when enabled in Settings.
    """)

    st.subheader("Execution Steps")
    st.markdown("""
    1. Open `app.py` with Streamlit (`streamlit run app.py`).
    2. Review the **Dashboard** — wallets refresh with daily ₹1000 credit and geopolitics sentiment auto-refreshes.
    3. Go to **Run Analysis** to scan all market segments (stocks, ETFs, Gold, Penny Stocks) and see BUY CANDIDATE signals.
    4. On **Dashboard** → Buy Candidates, click "Paper Buy" for any candidate (manual), or enable Auto Trade in **Settings** for automatic buying.
    5. Monitor positions on **Portfolio** — trailing stop status, unrealized P&L, equity curve.
    6. View **Trade History** for all BUY/SELL records and realized P&L.
    7. Configure risk limits in **Settings** (auto-debit ₹100–₹500 per stock, max exposure, daily contribution).
    """)

    st.subheader("Functionalities Implemented")
    st.markdown("""
    | Feature | Description |
    |---|---|
    | Auto ₹1000 Daily Credit | Every day, ₹1000 credited to Cash Wallet (paper money) |
    | Auto Max ₹500 per Stock | Agent debits up to ₹500 per stock on BUY CANDIDATE signals |
    | 3-Wallet System | Cash / Invested / Gains with real-time P&L tracking |
    | Geopolitics Sentiment | RSS headlines refresh before scans; bullish/bearish/neutral modifier |
    | Technical Indicators | RSI, EMA20/EMA50, MACD, ATR, Support/Resistance |
    | Volume Confirmation | BUY CANDIDATE only if volume > 1.2× 20-day average |
| Signal Strength Score (0–100) | Normalized conviction from raw score |
| Risk:Reward ≥ 2:1 Filter | Auto-buy only if potential gain ≥ 2× risk |
| Trailing Stop-Loss | Initialized at entry stop-loss, moves up only if price rises |
| Adaptive Auto-Tune | Optional learning layer re-optimizes signal thresholds from backtest results |
    | Top 15 per Segment | Scans Stocks + ETFs + Gold + Penny Stocks; shows top 15 per segment |
    | Paper Trading | Virtual money only — no real brokerage, no real money |
    | Backtest | Test signal logic on 6 months of historical data |
    | Telegram Alerts | Send trade/scan alerts via Telegram Bot |
    | Data Persistence | All state stored in local `data/` JSON files |
    """)

    st.subheader("Auto-Trading Decision Logic")
    st.markdown("""
    The agent takes automatic trading decisions based on:
    
    **Step 1 — Geopolitics**: Before every scan, RSS headlines are analyzed for bullish/bearish/neutral sentiment. 
    - Bullish (≥ +3): +1 score boost to all candidates
    - Bearish (≤ -3): -1 score penalty
    
    **Step 2 — Technical Scan**: Each symbol is scored (−5 to +5) using EMA trend, RSI, MACD, support/resistance, and volume.
    
    **Step 3 — Classification**: 
    - ≥ +3 → BUY CANDIDATE
    - == +2 → WATCH
    - ≤ −2 → EXIT REVIEW
    
    **Step 4 — Risk Gate**: Only BUY CANDIDATES with R:R ≥ 2:1 qualify for auto-buy.
    
    **Step 5 — Execution**: If Auto Trade is enabled and Cash Wallet has sufficient funds, debits up to ₹500 per stock (qty = ₹500 ÷ price) and opens a position with a trailing stop-loss.
    
    All decisions are logged in `signals_log.json` for post-scan analysis.
    """)

    st.subheader("Adaptive Learning")
    st.markdown("""
    The adaptive layer replaces hardcoded signal thresholds with data-tuned values discovered from backtesting:

    **Parameters tuned**:
    - `rsi_oversold` / `rsi_overbought` — RSI entry/exit bands
    - `volume_ratio` — minimum volume vs 20-day average to confirm a breakout
    - `atr_multiplier` — stop-loss distance from entry price
    - `buy_threshold` — score required for BUY CANDIDATE classification
    - `geo_weight` — whether geopolitics adjusts the score (±1) or is ignored
    - `rr_gate` — minimum R:R ratio to auto-buy

    **How it works**:
    1. Turn **Enable Adaptive Auto-Tune** ON in Settings (OFF by default for safety).
    2. Click **Auto Tune Now** or wait for the retrain interval (default 30 days).
    3. The agent runs a parameter sweep over backtest history, scores each combo by expectancy (win rate × total return − drawdown penalty), and saves the best combo to `data/adaptive_best_params.json`.
    4. Subsequent scans apply the tuned params instead of hardcoded defaults.

    **Guardrails**: a minimum trade count is required before a combo is trusted, and the previous best params are kept if no new combo improves expectancy. Tuned params do NOT guarantee future results — paper-trade first.
    """)

# ---------------- Footer ----------------
st.divider()
st.caption("""
⚠️ DISCLAIMER: This is a research and paper-trading prototype. It is NOT SEBI-registered investment advice.
Signals are generated by deterministic technical indicators (RSI, EMA, MACD, ATR) + geopolitics sentiment.
No real money is traded. Past/simulated performance does not guarantee future results.

AIM-Agent - Self-hosted, local-first, privacy-focused.
Built with Python, Streamlit, yfinance, and Telegram Bot API.
No paid AI APIs. No external database. No login/signup.

New in this version:
• Auto ₹1000 Daily Credit → Every day, ₹1000 is automatically credited to your Cash Wallet (paper/virtual money).
• Auto Max ₹500 per Stock → The agent decides how much to invest in each stock (up to ₹500), based on signal quality.
• 3-Wallet System: Cash / Invested / Gains
• Geopolitics sentiment that refreshes before market status
• Historical backtesting on old performance data
• Signal Distribution chart on Dashboard
• Portfolio Equity Curve chart
• Volume confirmation, Signal Strength score, R:R≥2 filter, Trailing stop-loss

""")
