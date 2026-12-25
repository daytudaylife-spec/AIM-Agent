"""
Shared UI components for AIM-Agent pages.
All dynamic strings are HTML-escaped; HTML is compacted to single-line blocks so
CommonMark never misparses indented lines as <pre><code> blocks.
"""
import html

import plotly.graph_objects as go
import streamlit as st

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def compact_html(markup: str) -> str:
    """Strip indentation and blank lines so Streamlit never treats HTML as code blocks."""
    return " ".join(line.strip() for line in markup.splitlines() if line.strip())


def render_html(markup: str) -> None:
    """Render compacted HTML cleanly via st.markdown."""
    st.markdown(compact_html(markup), unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "") -> None:
    """Render a consistent responsive page title and subtitle."""
    safe_title = html.escape(str(title))
    safe_sub = html.escape(str(subtitle)) if subtitle else ""
    sub_html = f'<p class="section-subtitle">{safe_sub}</p>' if safe_sub else ""
    render_html(
        f"""
        <div class="section-header">
          <h1 class="page-title">{safe_title}</h1>
          {sub_html}
        </div>
        """
    )


def section_header(title: str, subtitle: str = "") -> None:
    """Render a section heading."""
    safe_title = html.escape(str(title))
    safe_sub = html.escape(str(subtitle)) if subtitle else ""
    sub_html = f'<p class="section-subtitle">{safe_sub}</p>' if safe_sub else ""
    render_html(
        f"""
        <div class="section-header compact">
          <div class="section-title">{safe_title}</div>
          {sub_html}
        </div>
        """
    )


def _metric_card_html(label: str, value: str, value_class: str = "", caption: str = "") -> str:
    safe_label = html.escape(str(label))
    safe_val = html.escape(str(value))
    safe_cls = html.escape(str(value_class))
    safe_cap = html.escape(str(caption)) if caption else ""
    cap_html = f'<p class="metric-caption">{safe_cap}</p>' if safe_cap else ""
    return compact_html(
        f"""
        <div class="metric-card">
          <span class="metric-label">{safe_label}</span>
          <p class="metric-value {safe_cls}">{safe_val}</p>
          {cap_html}
        </div>
        """
    )


def metric_card(label: str, value: str, value_class: str = "", caption: str = "") -> None:
    """Render a single metric card using escaped, compacted HTML/CSS."""
    st.markdown(_metric_card_html(label, value, value_class, caption), unsafe_allow_html=True)


def metric_grid(cards: list[dict], columns_desktop: int = 4) -> None:
    """
    Render a responsive CSS grid of metric cards.
    Automatically reflows from 4 -> 2 -> 1 columns across desktop, tablet, and phone.
    """
    items_html = "".join(
        _metric_card_html(
            c.get("label", ""),
            c.get("value", ""),
            c.get("value_class", ""),
            c.get("caption", ""),
        )
        for c in cards
    )
    grid_cls = "metric-grid-3" if columns_desktop == 3 else "metric-grid"
    render_html(f'<div class="{grid_cls}">{items_html}</div>')


def status_card(title: str, items: list[tuple[str, str, str]]) -> None:
    """Render a status card with key-value rows and color-coded value pills."""
    safe_title = html.escape(str(title))
    rows = []
    for label, value, badge_class in items:
        safe_l = html.escape(str(label))
        safe_v = html.escape(str(value))
        safe_b = html.escape(str(badge_class or "info"))
        rows.append(
            f'<div class="kv-row">'
            f'<span class="kv-label">{safe_l}</span>'
            f'<span class="kv-value status-text-{safe_b}">{safe_v}</span>'
            f"</div>"
        )
    render_html(
        f"""
        <div class="glass-card">
          <div class="section-header compact">
            <div class="section-title" style="font-size: 1rem;">{safe_title}</div>
          </div>
          {''.join(rows)}
        </div>
        """
    )


def signal_badge(signal: str) -> str:
    """Return HTML badge for signal type."""
    classes = {
        "BUY CANDIDATE": "badge badge-buy",
        "WATCH": "badge badge-watch",
        "WAIT": "badge badge-wait",
        "EXIT REVIEW": "badge badge-exit",
        "DATA UNAVAILABLE": "badge badge-data",
    }
    cls = classes.get(signal, "badge badge-data")
    return f'<span class="{cls}">{html.escape(str(signal))}</span>'


def notification_pill(message: str, kind: str = "info", timestamp: str = "") -> None:
    """Render a notification pill."""
    icon_map = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
    icon = icon_map.get(kind, "•")
    safe_kind = html.escape(str(kind))
    safe_msg = html.escape(str(message))
    safe_ts = html.escape(str(timestamp))
    render_html(
        f"""
        <div class="notif-pill notif-{safe_kind}">
          <span class="notif-icon">{icon}</span>
          <span class="notif-message">{safe_msg}</span>
          <span class="notif-time">{safe_ts}</span>
        </div>
        """
    )


def empty_state(icon: str = "📭", message: str = "No data available.") -> None:
    """Render an empty state."""
    safe_icon = html.escape(str(icon))
    safe_msg = html.escape(str(message))
    render_html(
        f"""
        <div class="empty-state">
          <span class="empty-state-icon">{safe_icon}</span>
          <p class="empty-state-text">{safe_msg}</p>
        </div>
        """
    )


def section_divider() -> None:
    """Render a section divider."""
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)


def glass_card(title: str = "", content_func=None, padding_sm: bool = False) -> None:
    """Render a glass card with optional title and content function."""
    padding_class = " padding-sm" if padding_sm else ""
    title_html = (
        f'<div class="section-title" style="font-size: 1rem;">{html.escape(str(title))}</div>'
        if title
        else ""
    )
    if content_func is None:
        render_html(f'<div class="glass-card{padding_class}">{title_html}</div>')
        return
    if title_html:
        render_html(title_html)
    content_func()


def cache_preservation_notice() -> None:
    """Render an important persistent notice advising users not to clear local cache/data."""
    render_html(
        """
        <div class="glass-card" style="border-left: 4px solid #f59e0b; background: rgba(245, 158, 11, 0.08); margin: 0.5rem 0 1rem 0;">
          <div style="font-weight: 700; color: #fbbf24; font-size: 0.96rem; margin-bottom: 0.35rem;">
            ⚠️ Important Notice — Do NOT Clear Browser Site Data or Local <code>data/</code> Cache
          </div>
          <div style="font-size: 0.84rem; color: var(--text-primary); line-height: 1.5;">
            Clearing local app data or <code>data/market_cache/</code> removes critical historical context and affects accuracy:
            <ul style="margin: 0.35rem 0 0.25rem 1.15rem; padding: 0;">
              <li><b>OHLCV Cache (<code>data/market_cache/</code>):</b> Keeps <code>1h (60d)</code> &amp; <code>1d (6mo)</code> candles warm so RSI, EMA20/50, ADX, VWAP, ATR, and holiday previous-day analysis stay accurate without Yahoo Finance rate-limit gaps.</li>
              <li><b>SQLite ACID Ledger (<code>data/aim_agent.db</code>):</b> Stores transactional Cash/Invested/Gains wallets, open positions, trailing stops, and relational <code>scan_runs → signals → trades</code> lineage.</li>
              <li><b>Validation &amp; Gameplan Files:</b> Keep <code>backtest.json</code> (Auto Trade unlock), <code>premarket_plan.json</code> (next-open picks), <code>adaptive_best_params.json</code>, and <code>watchlist.json</code> intact, and keep your system clock in <code>Asia/Kolkata (IST)</code> for holiday &amp; EOD windows.</li>
            </ul>
          </div>
        </div>
        """
    )


def getting_started_guide() -> None:
    """Render the responsive 3-step getting started guide."""
    render_html(
        """
        <div class="guide-grid">
          <div class="guide-step">
            <div class="guide-icon">📊</div>
            <div class="guide-title">Step 1: Run Backtest</div>
            <div class="guide-desc">Open <b>Backtest</b> in the main nav and run a backtest on any symbol to validate the strategy.</div>
          </div>
          <div class="guide-step">
            <div class="guide-icon">🤖</div>
            <div class="guide-title">Step 2: Enable Auto Trade</div>
            <div class="guide-desc">Open <b>Settings</b> and enable Auto Trade (virtual ₹500+ allocation per asset).</div>
          </div>
          <div class="guide-step">
            <div class="guide-icon">🔄</div>
            <div class="guide-title">Step 3: Activate Autonomous Agent</div>
            <div class="guide-desc">Click <b>Start Auto Agent</b> in the top bar or Dashboard to run autonomously.</div>
          </div>
        </div>
        """
    )


def why_no_trades_diagnostic(
    engine,
    backtest_exists: bool,
    auto_trade_enabled: bool,
    cash: float,
    market_open: bool,
    telegram_configured: bool,
    require_backtest: bool = True,
    auto_debit: float = 500.0,
) -> list[dict]:
    """Diagnose why the bot isn't trading and return actionable message dicts."""
    messages = []

    if require_backtest and not backtest_exists:
        messages.append({
            "kind": "info",
            "message": "🧪 Backtest not yet run — Start **Auto Agent** to run autonomous backtest validation automatically, or run one manually on the **Backtest** page.",
        })

    if auto_trade_enabled and require_backtest and not backtest_exists:
        messages.append({
            "kind": "warning",
            "message": "🔒 Auto Trade is waiting for initial backtest validation — Auto Agent will run it automatically on the next cycle.",
        })

    if not auto_trade_enabled:
        messages.append({
            "kind": "info",
            "message": "🤖 Auto Trade is currently OFF — enable it in **Settings** or **Wallet** to allow automatic paper entries.",
        })

    if not market_open:
        messages.append({
            "kind": "info",
            "message": "🕒 NSE Market is currently CLOSED (Mon–Fri 09:15–15:30 IST). Crypto (24/7) and US Stocks (active hours) still scan in Active Markets mode.",
        })

    if cash < auto_debit:
        messages.append({
            "kind": "info",
            "message": f"💰 Cash Wallet is ₹{cash:,.2f} — below your ₹{auto_debit:,.0f} per-trade allocation.",
        })

    if not telegram_configured:
        messages.append({
            "kind": "info",
            "message": "ℹ️ Telegram Bot Token not configured — in-app notifications work; add TELEGRAM_BOT_TOKEN to .env for mobile alerts.",
        })

    if not messages:
        messages.append({
            "kind": "success",
            "message": "✅ All systems operational — autonomous scanning and paper trading are ready.",
        })

    return messages


def render_signal_chart(symbol: str, analysis: dict) -> None:
    """Render a compact responsive Plotly price chart with EMA & key levels."""
    from core.market_data import fetch_ohlcv

    df = fetch_ohlcv(symbol, period="1mo", interval="1h")
    if df is None or df.empty:
        return

    tail_df = df.tail(60)
    ema20 = tail_df["Close"].ewm(span=20, adjust=False).mean()
    ema50 = tail_df["Close"].ewm(span=50, adjust=False).mean()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=tail_df.index,
            y=tail_df["Close"],
            mode="lines",
            name="Close",
            line=dict(color="#38bdf8", width=2.2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=tail_df.index,
            y=ema20,
            mode="lines",
            name="EMA20",
            line=dict(color="#22c55e", width=1.4, dash="dot"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=tail_df.index,
            y=ema50,
            mode="lines",
            name="EMA50",
            line=dict(color="#f59e0b", width=1.4, dash="dash"),
        )
    )

    if analysis.get("stop_loss") is not None:
        fig.add_hline(
            y=analysis["stop_loss"],
            line_dash="dot",
            line_color="#ef4444",
            annotation_text=f"SL ₹{analysis['stop_loss']}",
            annotation_position="bottom right",
        )
    if analysis.get("target_price") is not None:
        fig.add_hline(
            y=analysis["target_price"],
            line_dash="dot",
            line_color="#10b981",
            annotation_text=f"Target ₹{analysis['target_price']}",
            annotation_position="top right",
        )

    fig.update_layout(
        title=dict(text=f"{symbol} • 1H Trend & Levels", font=dict(size=12, color="#94a3b8")),
        height=260,
        margin=dict(t=36, b=48, l=12, r=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=11, color="#94a3b8"),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
        hovermode="x unified",
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="rgba(51,65,85,0.4)"),
    )
    st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
