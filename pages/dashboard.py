"""Dashboard page — overview, wallets, autonomous status, geopolitics, heatmap, signals."""
import html
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import BACKTEST_FILE, REQUIRE_BACKTEST_VALIDATION_DEFAULT, SIGNALS_LOG_FILE, TELEGRAM_BOT_TOKEN
from core.app_helpers import is_backtest_validated, load_json, load_notifications, load_settings
from core.geopolitics import refresh_geopolitics
from core.market_data import get_market_status, get_market_status_detail, get_next_nse_open
from core.market_discovery import get_geopolitics_sector_plan, load_premarket_plan
from core.scan_service import (
    get_shared_scanner,
    start_autonomous_scanner,
    stop_autonomous_scanner,
)
from core.ui_components import (
    PLOTLY_CONFIG,
    cache_preservation_notice,
    empty_state,
    getting_started_guide,
    metric_grid,
    notification_pill,
    page_header,
    render_html,
    render_signal_chart,
    section_divider,
    section_header,
    status_card,
    why_no_trades_diagnostic,
)


def render(engine, scan_service, geo_data, push_notification, last_scan_results):
    """Render the responsive Dashboard page."""
    settings = load_settings()
    daily_contrib = float(settings.get("daily_contribution", 1000.0))
    engine.add_daily_contribution(amount=daily_contrib)

    geo = st.session_state.get("geo_data") or refresh_geopolitics()
    st.session_state["geo_data"] = geo

    results = st.session_state.get("last_scan_results", last_scan_results) or []
    wallets = engine.get_wallets()
    positions = engine.get_open_positions()
    auto_trade_enabled = bool(engine.portfolio.get("auto_trade_enabled", False))
    scanner = get_shared_scanner()
    scanner_running = scanner is not None and scanner.is_alive()
    scanner_status = scanner.get_status() if scanner else {}

    backtest_exists = is_backtest_validated()
    require_bt = bool(
        settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT)
    )
    telegram_configured = bool(TELEGRAM_BOT_TOKEN)
    market_status = get_market_status()
    market_detail = get_market_status_detail()
    is_market_open = market_status == "OPEN"
    auto_debit = float(settings.get("auto_debit", 500.0))

    page_header(
        "📊 Portfolio & Market Command Center",
        "Real-time 3-wallet overview, autonomous agent health, geopolitics & actionable signals",
    )

    # --- Diagnostics (single clean pass — no duplicate unpacking loop) ---
    diagnostics = why_no_trades_diagnostic(
        engine,
        backtest_exists=backtest_exists,
        auto_trade_enabled=auto_trade_enabled,
        cash=wallets["cash"],
        market_open=is_market_open,
        telegram_configured=telegram_configured,
        require_backtest=require_bt,
        auto_debit=auto_debit,
    )
    with st.expander("🩺 System Readiness & Trade Diagnostics", expanded=not backtest_exists):
        for d in diagnostics:
            kind = d.get("kind", "info")
            msg = d.get("message", "")
            if kind == "error":
                st.error(msg)
            elif kind == "warning":
                st.warning(msg)
            elif kind == "success":
                st.success(msg)
            else:
                st.info(msg)

        if not backtest_exists:
            getting_started_guide()

    cache_preservation_notice()

    # --- Responsive 4-Card Wallet Metrics ---
    pnl_class = "success" if wallets["gains"] >= 0 else "danger"
    metric_grid([
        {
            "label": "💰 Cash Wallet",
            "value": f"₹{wallets['cash']:,.2f}",
            "caption": "Available for new paper trades",
        },
        {
            "label": "📈 Invested Wallet",
            "value": f"₹{wallets['invested']:,.2f}",
            "value_class": "accent",
            "caption": f"{len(positions)} open position(s)",
        },
        {
            "label": "💎 Gains Wallet",
            "value": f"₹{wallets['gains']:,.2f}",
            "value_class": pnl_class,
            "caption": f"Realized ₹{wallets['realized_gains']:,.2f} | Unrealized ₹{wallets['unrealized_gains']:,.2f}",
        },
        {
            "label": "🏦 Net Portfolio",
            "value": f"₹{wallets['total_portfolio']:,.2f}",
            "caption": f"Deposited ₹{wallets['total_deposited']:,.2f}",
        },
    ])

    section_divider()

    # --- Autonomous Bot Status & Transparency ---
    section_header("🤖 Autonomous Agent Transparency")

    next_scan = scanner_status.get("next_scan_in_seconds")
    next_scan_str = (
        f"{next_scan // 60}m {next_scan % 60}s"
        if isinstance(next_scan, int)
        else "Paused"
    )
    col_status1, col_status2, col_status3 = st.columns(3)
    with col_status1:
        status_card(
            "📡 Market & Scheduler",
            [
                ("NSE Market", market_detail, "success" if is_market_open else "danger"),
                ("Auto Agent", "RUNNING" if scanner_running else "PAUSED", "success" if scanner_running else "warning"),
                ("Interval / Mode", f"{settings.get('scan_interval_minutes', 15)}m • {settings.get('scan_mode', 'active_markets')}", "info"),
                ("Next Cycle", next_scan_str, "info"),
                ("Cycles Completed", str(scanner_status.get("scans_completed", 0)), "info"),
            ],
        )
    with col_status2:
        bt_gate_ok = (not require_bt) or backtest_exists
        status_card(
            "🛡️ Auto Trade & Profit Lock",
            [
                ("Auto Trade", "ENABLED" if auto_trade_enabled else "DISABLED", "success" if auto_trade_enabled else "warning"),
                ("Backtest Gate", "PASSED" if bt_gate_ok else "REQUIRED", "success" if bt_gate_ok else "error"),
                ("Sizing & Partial", f"{'Conviction' if settings.get('conviction_sizing', True) else 'Flat'} • {'+1.5R 50% BE' if settings.get('partial_profit_booking', True) else 'Full TP'}", "info"),
                ("EOD Profit Lock", "ON (15:05–15:28)" if settings.get("eod_profit_lock", True) else "OFF", "success" if settings.get("eod_profit_lock", True) else "info"),
                ("Open Positions", str(len(positions)), "info"),
            ],
        )
    with col_status3:
        geo_plan = get_geopolitics_sector_plan(geo)
        status_card(
            "🌍 Geopolitics & Rotation",
            [
                ("Macro Regime", geo_plan.get("regime", "BALANCED"), "info"),
                ("Favored Sectors", ", ".join(geo_plan.get("favored_sectors", [])[:2]) or "Balanced", "success"),
                ("Geo Score", f"{geo.get('score', 0)} / 10 ({geo.get('sentiment', 'Neutral')})", "info"),
                ("Telegram Alerts", "CONFIGURED" if telegram_configured else "NOT CONFIGURED", "success" if telegram_configured else "warning"),
                ("Last Scan Assets", f"{len(results)} assets" if results else "None yet", "info"),
            ],
        )

    logs = load_json(SIGNALS_LOG_FILE, [])
    if isinstance(logs, list) and logs:
        last_log = logs[-1]
        if last_log.get("auto_added_watchlist") or last_log.get("profit_exits"):
            notes_parts = []
            if last_log.get("auto_added_watchlist"):
                notes_parts.append(
                    f"📌 **Auto-Watchlist Promoted:** {', '.join(last_log['auto_added_watchlist'])}"
                )
            if last_log.get("profit_exits"):
                exits_str = ", ".join(
                    f"{p['symbol']} ({p['exit_type']})" for p in last_log["profit_exits"] if p.get("success")
                )
                if exits_str:
                    notes_parts.append(f"💰 **Profit/Reversal Exits:** {exits_str}")
            if notes_parts:
                st.info(" • ".join(notes_parts))

    section_divider()

    # --- Holiday / Next-Market-Open Gameplan & Stock Suggestions ---
    next_open_dt = get_next_nse_open()
    premarket_plan = load_premarket_plan()
    section_header(
        f"📅 Next Market Open Gameplan ({next_open_dt.strftime('%a %d %b %Y, %H:%M IST')})",
        "Uses previous trading days' data during holidays/off-hours to stage NSE suggestions; re-checks live geopolitics once NSE opens before buying.",
    )
    col_pm1, col_pm2 = st.columns([3, 1.3])
    with col_pm1:
        if premarket_plan.get("suggestions"):
            st.caption(
                f"Prepared: `{str(premarket_plan.get('prepared_at', ''))[:16]}` • "
                f"Market Context: **{premarket_plan.get('prep_reason', market_detail)}** • "
                f"Geopolitics: **{premarket_plan.get('geo_regime', 'BALANCED')}** ({premarket_plan.get('geo_score', 0)}/10) • "
                f"Analyzed {premarket_plan.get('total_analyzed', 0)} NSE assets"
            )
        else:
            st.info(
                f"No next-open suggestions staged yet for **{next_open_dt.strftime('%a %d %b %Y, %H:%M IST')}**. "
                "Start Auto Agent or click the button to prepare from previous trading days' data + geopolitics."
            )
    with col_pm2:
        if st.button("📅 Prepare Holiday / Next-Open Picks", key="btn_prep_next_open", width="stretch"):
            with st.spinner("Analyzing previous trading days' NSE data + geopolitics..."):
                premarket_plan = scan_service.prepare_holiday_and_next_open_plan(geo=geo, force=True)
                st.session_state["agent_notifications"] = load_notifications([])[-50:]
            st.success(f"Staged {len(premarket_plan.get('suggestions', []))} NSE suggestions for {premarket_plan.get('next_open_label')}.")
            st.rerun()

    if premarket_plan.get("suggestions"):
        pm_df = pd.DataFrame(
            [
                {
                    "Symbol": s.get("symbol"),
                    "Sector": s.get("sector"),
                    "Signal": s.get("signal"),
                    "Score": s.get("score"),
                    "Geo Bonus": s.get("geo_sector_bonus", 0),
                    "Last Close (₹)": s.get("last_close"),
                    "Stop Loss (₹)": s.get("stop_loss"),
                    "Target (₹)": s.get("target_price"),
                    "R:R": s.get("risk_reward_ratio"),
                    "ADX": s.get("adx"),
                }
                for s in premarket_plan["suggestions"]
            ]
        )
        st.dataframe(pm_df, width="stretch")

    section_divider()

    # --- Wallet Allocation + Geopolitics ---
    col_chart, col_geo = st.columns([1, 1.2])

    with col_chart:
        section_header("📊 Wallet Allocation")
        fig_wallet = go.Figure(
            data=[
                go.Pie(
                    labels=["Cash", "Invested", "Unrealized Gains"],
                    values=[
                        max(wallets["cash"], 0),
                        max(wallets["invested"], 0),
                        max(wallets["unrealized_gains"], 0),
                    ],
                    hole=0.52,
                    marker=dict(
                        colors=["#38bdf8", "#22c55e", "#f59e0b"],
                        line=dict(color="#0f172a", width=2),
                    ),
                    textinfo="percent",
                    textposition="inside",
                    insidetextorientation="horizontal",
                    hoverinfo="label+value+percent",
                    textfont=dict(size=11, color="#f1f5f9"),
                )
            ]
        )
        fig_wallet.update_layout(
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.06,
                xanchor="center",
                x=0.5,
                font=dict(size=10, color="#cbd5e1"),
            ),
            margin=dict(t=16, b=48, l=12, r=12),
            height=290,
            font=dict(size=11, color="#94a3b8"),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_wallet, width="stretch", config=PLOTLY_CONFIG)

    with col_geo:
        section_header("🌍 Geopolitics Sentiment")
        sentiment = html.escape(str(geo.get("sentiment", "Neutral")))
        score = geo.get("score", 0)
        color = "#22c55e" if score >= 3 else ("#ef4444" if score <= -3 else "#f59e0b")
        render_html(
            f"""
            <div class="glass-card">
              <div style="border-left: 4px solid {color}; padding-left: 1rem; margin-bottom: 0.75rem;">
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap;">
                  <div>
                    <div class="metric-label">Sentiment</div>
                    <div style="font-size: 1.25rem; font-weight: 700; color: var(--text-primary);">{sentiment}</div>
                  </div>
                  <div style="text-align: right;">
                    <div class="metric-label">Score / 10</div>
                    <div style="font-size: 1.25rem; font-weight: 700; color: {color};">{score}</div>
                  </div>
                </div>
              </div>
              <div style="font-size: 0.78rem; color: var(--text-muted);">
                Last Refresh: {html.escape(str(geo.get('last_refresh', 'N/A'))[:16])}
              </div>
            </div>
            """
        )
        if geo.get("reasons"):
            with st.expander("View Headlines & Reasons", expanded=False):
                for r in geo["reasons"]:
                    st.write(f"• {r}")

    section_divider()

    # --- Sector Heatmap ---
    section_header("🔥 Sector Heatmap")
    if results:
        cat_data = {}
        for r in results:
            cat = r.get("category") or "Other"
            if cat not in cat_data:
                cat_data[cat] = {"buy": 0, "watch": 0, "wait": 0, "exit": 0, "total": 0}
            cat_data[cat]["total"] += 1
            sig = r.get("signal", "WAIT")
            if sig == "BUY CANDIDATE":
                cat_data[cat]["buy"] += 1
            elif sig == "WATCH":
                cat_data[cat]["watch"] += 1
            elif sig == "EXIT REVIEW":
                cat_data[cat]["exit"] += 1
            else:
                cat_data[cat]["wait"] += 1

        heatmap_cats = list(cat_data.keys())
        heatmap_z = []
        heatmap_text = []
        for cat in heatmap_cats:
            d = cat_data[cat]
            buy_pct = round((d["buy"] / d["total"]) * 100, 1) if d["total"] > 0 else 0
            heatmap_z.append([buy_pct])
            heatmap_text.append([f"{buy_pct}% Buy ({d['buy']}/{d['total']})"])

        fig_heat = go.Figure(
            data=go.Heatmap(
                z=heatmap_z,
                x=["Buy Signal %"],
                y=heatmap_cats,
                colorscale=[[0, "#ef4444"], [0.5, "#f59e0b"], [1, "#22c55e"]],
                text=heatmap_text,
                hoverinfo="text",
                showscale=True,
            )
        )
        fig_heat.update_layout(
            title=dict(text="Buy Signal % by Category", font=dict(size=12, color="#94a3b8")),
            height=max(220, 45 * len(heatmap_cats) + 60),
            margin=dict(t=44, b=20, l=20, r=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8"),
        )
        st.plotly_chart(fig_heat, width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("Run a market scan to see the sector heatmap.")

    section_divider()

    # --- Live Bot Activity (synced from persistent notifications.json) ---
    section_header("🔔 Live Bot Activity")
    notifications = load_notifications([])[-50:]
    st.session_state["agent_notifications"] = notifications

    if notifications:
        for n in reversed(notifications[-8:]):
            notification_pill(n["message"], kind=n.get("kind", "info"), timestamp=n.get("timestamp", ""))
        if len(notifications) > 8:
            with st.expander(f"📋 Full Notification History ({len(notifications)})", expanded=False):
                for n in reversed(notifications):
                    notification_pill(
                        n["message"], kind=n.get("kind", "info"), timestamp=n.get("timestamp", "")
                    )
    else:
        empty_state("📭", "No bot activity yet. Click 'Run Scan Now' or 'Start Auto Agent'.")

    section_divider()

    # --- Latest Signals ---
    section_header("📈 Latest Market Signals")
    if results:
        sig_counts = {}
        for r in results:
            s = r.get("signal", "WAIT")
            sig_counts[s] = sig_counts.get(s, 0) + 1

        col_pie, col_table = st.columns([1, 2])
        with col_pie:
            if sig_counts:
                labels = list(sig_counts.keys())
                values = list(sig_counts.values())
                color_map = {
                    "BUY CANDIDATE": "#10b981",
                    "WAIT": "#f59e0b",
                    "WATCH": "#eab308",
                    "EXIT REVIEW": "#ef4444",
                    "DATA UNAVAILABLE": "#9ca3af",
                }
                pie_colors = [color_map.get(lbl, "#9ca3af") for lbl in labels]
                fig_pie = go.Figure(
                    data=[
                        go.Pie(
                            labels=labels,
                            values=values,
                            marker=dict(colors=pie_colors, line=dict(color="#0f172a", width=2)),
                            textinfo="value+percent",
                            textposition="inside",
                            insidetextorientation="horizontal",
                            hoverinfo="label+value+percent",
                            hole=0.45,
                            textfont=dict(size=11, color="#f1f5f9"),
                        )
                    ]
                )
                fig_pie.update_layout(
                    title=dict(text="Signal Distribution", font=dict(size=12, color="#94a3b8")),
                    showlegend=True,
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.06,
                        xanchor="center",
                        x=0.5,
                        font=dict(size=10, color="#cbd5e1"),
                    ),
                    margin=dict(t=48, b=56, l=12, r=12),
                    height=300,
                    font=dict(size=11, color="#94a3b8"),
                    paper_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_pie, width="stretch", config=PLOTLY_CONFIG)

        with col_table:
            signal_df = pd.DataFrame(
                [
                    {
                        "Symbol": r.get("symbol", ""),
                        "Category": r.get("category", ""),
                        "Signal": r.get("signal", "WAIT"),
                        "Price": r.get("price"),
                        "RSI": r.get("rsi"),
                        "ADX": r.get("adx"),
                        "VWAP": r.get("vwap"),
                        "Score": r.get("score", 0),
                        "R:R": r.get("risk_reward_ratio", 0),
                        "Strength": int(r.get("signal_strength", 0)),
                        "Source": r.get("params_source", "default thresholds"),
                        "Auto": (
                            "✅"
                            if r.get("auto_executed")
                            else ("❌" if r.get("auto_executed") is False else "—")
                        ),
                    }
                    for r in results
                ]
            )

            def highlight_signal(val):
                if val == "BUY CANDIDATE":
                    return "background-color: var(--success-bg); color: var(--success-text); font-weight: 700;"
                elif val == "EXIT REVIEW":
                    return "background-color: var(--danger-bg); color: var(--danger-text); font-weight: 700;"
                elif val == "WATCH":
                    return "background-color: var(--warning-bg); color: var(--warning-text); font-weight: 700;"
                return "background-color: rgba(148, 163, 184, 0.15); color: var(--text-muted); font-weight: 600;"

            st.dataframe(signal_df.style.map(highlight_signal, subset=["Signal"]), width="stretch")

        # Buy candidates quick trade
        buy_candidates = [r for r in results if r.get("signal") == "BUY CANDIDATE" and r.get("price")]
        if buy_candidates:
            section_divider()
            section_header("🟢 Buy Candidates — Quick Paper Trade")
            for r in buy_candidates:
                sym = r["symbol"]
                holding = engine.get_position(sym)
                badge_txt = " (Already Holding)" if holding else ""
                with st.expander(f"{sym} — ₹{r['price']}{badge_txt}", expanded=False):
                    render_signal_chart(sym, r)
                    st.write(f"**Reasons:** {', '.join(r.get('reasons', []))}")
                    st.write(
                        f"**Stop Loss:** ₹{r.get('stop_loss')} | "
                        f"**Target:** ₹{r.get('target_price', 'N/A')} | "
                        f"**R:R:** {r.get('risk_reward_ratio', 0):.2f}:1"
                    )
                    st.progress(
                        min(1.0, max(0.0, int(r.get("signal_strength", 0)) / 100.0)),
                        text=f"Signal Strength: {int(r.get('signal_strength', 0))}/100",
                    )
                    if r.get("good_for_paper_trade"):
                        st.success("✅ Price or signal momentum improved since last scan")

                    colb1, colb2 = st.columns([2, 1])
                    with colb1:
                        buy_notes = st.text_input(
                            "Trade Notes (optional)",
                            key=f"notes_buy_{sym}",
                            placeholder="Entry thesis...",
                        )
                        btn_label = f"Add to {sym}" if holding else f"Paper Buy {sym}"
                        if st.button(btn_label, key=f"buy_{sym}", type="primary", width="stretch"):
                            price = r["price"]
                            rr_gate = float(r.get("effective_rr_gate", 2.0))
                            if r.get("risk_reward_ratio", 0) < rr_gate:
                                st.error(f"R:R too low ({r.get('risk_reward_ratio', 0):.2f} < {rr_gate:.1f}:1)")
                            else:
                                was_enabled = engine.portfolio.get("auto_trade_enabled", False)
                                if not was_enabled:
                                    engine.set_auto_trade(True)
                                try:
                                    ctx = {
                                        "rsi": r.get("rsi"),
                                        "ema20": r.get("ema20"),
                                        "ema50": r.get("ema50"),
                                        "macd_signal": r.get("macd_signal"),
                                        "volume_confirmed": r.get("volume_confirmed"),
                                        "geo_score": geo.get("score", 0),
                                        "score": r.get("score"),
                                        "risk_reward_ratio": r.get("risk_reward_ratio"),
                                    }
                                    ok, msg = engine.auto_buy(
                                        sym,
                                        price,
                                        r["stop_loss"],
                                        reason="Manual Quick Buy",
                                        notes=buy_notes,
                                        signal_context=ctx,
                                        allow_add=bool(holding),
                                        target_price=r.get("target_price"),
                                    )
                                finally:
                                    if not was_enabled:
                                        engine.set_auto_trade(False)

                                if ok:
                                    st.success(msg)
                                    push_notification(f"Manual Paper Buy: {sym} @ ₹{price}", kind="success")
                                    st.rerun()
                                else:
                                    st.error(msg)
                    with colb2:
                        st.caption("Allocation respects Settings → Auto Debit & Fractional Paper Trading.")
    else:
        empty_state("📊", "No scan results yet. Click 'Run Scan Now' in the top bar or below.")

    section_divider()

    # --- Action Buttons ---
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔄 RUN MARKET ANALYSIS NOW", type="primary", width="stretch"):
            with st.spinner("Scanning markets..."):
                new_results, new_geo = scan_service.run_scan_cycle(
                    auto_trade=None,
                    trade_open_markets_only=(settings.get("scan_mode", "active_markets") != "all_24_7"),
                )
                st.session_state["last_scan_results"] = new_results
                st.session_state["geo_data"] = new_geo
                st.session_state["agent_notifications"] = load_notifications([])[-50:]
                st.success(f"Scan complete. Analyzed {len(new_results)} assets.")
                st.rerun()
    with col_b:
        if scanner_running:
            if st.button("⏹ STOP AUTO SCANNING", width="stretch"):
                stop_autonomous_scanner(persist_setting=True)
                st.session_state["scanner"] = None
                st.session_state["auto_scan_enabled"] = False
                st.success("Auto scanning stopped.")
                st.rerun()
        else:
            if st.button("▶ START AUTO SCANNING", width="stretch"):
                with st.spinner("Starting Auto Agent & verifying backtest validation..."):
                    if require_bt and not is_backtest_validated():
                        scan_service.ensure_backtest_validation(geo_score=geo.get("score", 0))
                    s = start_autonomous_scanner(persist_setting=True)
                    st.session_state["scanner"] = s
                    st.session_state["auto_scan_enabled"] = True
                st.success("Autonomous scanning started!")
                st.rerun()
