"""Trade History page — performance analytics, decision log, journaling, CSV export."""
import html
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.database import get_lineage_stats
from core.ui_components import (
    PLOTLY_CONFIG,
    empty_state,
    metric_grid,
    page_header,
    render_html,
    section_divider,
    section_header,
)


def render(engine, push_notification):
    """Render the responsive Trade History page."""
    page_header(
        "📜 Agent Performance & Trade Journal",
        "Realized P&L, decision context per trade, editable journal notes & CSV export",
    )

    analytics = engine.get_performance_analytics()
    decisions = engine.get_decision_log()
    trades = engine.get_trade_history()

    if not trades:
        empty_state("📭", "No trades yet. Start paper trading to build your journal.")
        return

    eff = analytics.get("efficiency_score", 0)
    grade = analytics.get("efficiency_grade", "N/A")
    grade_color = "success" if eff >= 60 else ("warning" if eff >= 40 else "danger")

    wr_class = "success" if analytics["win_rate"] >= 50 else "danger"
    winning_trades = analytics.get("winning_trades", 0)
    losing_trades = analytics.get("losing_trades", 0)
    pnl_class = "success" if analytics["net_profit"] >= 0 else "danger"
    pf = analytics.get("profit_factor", 0.0)
    pf_str = "∞" if pf == float("inf") else f"{pf:.2f}"

    metric_grid([
        {
            "label": "Agent Efficiency",
            "value": f"{eff}/100",
            "value_class": grade_color,
            "caption": grade,
        },
        {
            "label": "Completed Trades",
            "value": str(analytics["total_trades"]),
            "caption": f"Open positions: {analytics['open_positions']}",
        },
        {
            "label": "Win Rate",
            "value": f"{analytics['win_rate']}%",
            "value_class": wr_class,
            "caption": f"{winning_trades}W / {losing_trades}L",
        },
        {
            "label": "Net Realized P&L",
            "value": f"₹{analytics['net_profit']:,.2f}",
            "value_class": pnl_class,
            "caption": f"Profit Factor: {pf_str}",
        },
    ])

    section_divider()

    # Monthly P&L Chart
    section_header("📊 Monthly Realized P&L")
    monthly_pnl = analytics.get("monthly_pnl", {})
    if monthly_pnl:
        months = sorted(monthly_pnl.keys())
        monthly_values = [monthly_pnl[m] for m in months]
        fig_monthly = go.Figure(
            data=[
                go.Bar(
                    x=months,
                    y=monthly_values,
                    marker_color=["#22c55e" if v >= 0 else "#ef4444" for v in monthly_values],
                    text=[f"₹{v:,.0f}" for v in monthly_values],
                    textposition="auto",
                )
            ]
        )
        fig_monthly.update_layout(
            title="Monthly Realized P&L",
            xaxis_title="Month",
            yaxis_title="P&L (₹)",
            height=290,
            margin=dict(t=40, b=20, l=16, r=16),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8"),
        )
        st.plotly_chart(fig_monthly, width="stretch", config=PLOTLY_CONFIG)
    else:
        st.info("No completed sell trades yet for monthly chart.")

    section_divider()

    # Symbol Performance
    section_header("📋 Performance by Symbol")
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
        st.dataframe(pd.DataFrame(sym_data), width="stretch")
    else:
        st.info("No closed symbol trades yet.")

    section_divider()

    # Risk Metrics
    section_header("⚠️ Risk Metrics")
    metric_grid([
        {"label": "Max Win", "value": f"₹{analytics['max_win']:,.2f}", "value_class": "success", "caption": "Best single trade"},
        {"label": "Max Loss", "value": f"₹{analytics['max_loss']:,.2f}", "value_class": "danger", "caption": "Worst single trade"},
        {"label": "Avg Win", "value": f"₹{analytics['avg_win']:,.2f}", "value_class": "success", "caption": "Average winning trade"},
        {"label": "Avg Loss", "value": f"₹{analytics['avg_loss']:,.2f}", "value_class": "danger", "caption": "Average losing trade"},
    ])

    section_divider()

    # Decision Log
    section_header("🧠 Decision Log — Why Each Trade Was Taken")
    lineage = get_lineage_stats()
    st.caption(
        f"Inspect indicator state at entry/exit & maintain your journal • "
        f"SQLite ACID Lineage: **{lineage['scan_runs']}** scans → **{lineage['signals']}** signals → **{lineage['trades']}** trades."
    )

    if decisions:
        for i, d in enumerate(decisions[::-1]):
            actual_idx = len(trades) - 1 - i
            pnl_val = d.get("pnl", 0)
            pnl_color = (
                "var(--success)" if pnl_val > 0 else ("var(--danger)" if pnl_val < 0 else "var(--text-muted)")
            )
            sc = d.get("signal_context", {}) or {}
            ec = d.get("exit_context", {}) or {}

            with st.expander(
                f"{d['type']} {d['symbol']} @ ₹{d['price']} — {str(d.get('date', ''))[:10]}",
                expanded=False,
            ):
                col_d1, col_d2 = st.columns([5, 1])
                with col_d1:
                    render_html(
                        f"""
                        <div class="decision-meta-row">
                          <span><span style="color: var(--text-muted);">Type:</span> <b>{html.escape(str(d['type']))}</b></span>
                          <span><span style="color: var(--text-muted);">Price:</span> <b>₹{html.escape(str(d['price']))}</b></span>
                          <span><span style="color: var(--text-muted);">Qty:</span> <b>{html.escape(str(d.get('quantity', 'N/A')))}</b></span>
                          <span><span style="color: var(--text-muted);">Date:</span> <b>{html.escape(str(d.get('date', ''))[:16])}</b></span>
                          <span><span style="color: var(--text-muted);">P&amp;L:</span> <b style="color: {pnl_color};">₹{pnl_val:,.2f}</b></span>
                        </div>
                        <div style="margin-bottom: 0.45rem; font-size: 0.88rem;">
                          <span style="color: var(--text-muted);">Reason:</span> <b>{html.escape(str(d.get('reason', 'N/A')))}</b>
                        </div>
                        <div style="margin-bottom: 0.5rem; font-size: 0.82rem; color: var(--text-muted);">
                          <b>Signal Context:</b> RSI={html.escape(str(sc.get('rsi', 'N/A')))} |
                          ADX={html.escape(str(sc.get('adx', 'N/A')))} |
                          VWAP={html.escape(str(sc.get('vwap', 'N/A')))} |
                          EMA20={html.escape(str(sc.get('ema20', 'N/A')))} |
                          EMA50={html.escape(str(sc.get('ema50', 'N/A')))} |
                          MACD={html.escape(str(sc.get('macd_signal', 'N/A')))} |
                          Volume={html.escape(str(sc.get('volume_confirmed', 'N/A')))} |
                          Geo={html.escape(str(sc.get('geo_score', 'N/A')))} |
                          R:R={html.escape(str(sc.get('risk_reward_ratio', 'N/A')))} |
                          Alloc=₹{html.escape(str(sc.get('allocated_amount', 'Default')))}
                          {f" | Scan={html.escape(str(d.get('scan_id') or sc.get('scan_id')))}" if (d.get('scan_id') or sc.get('scan_id')) else ""}
                          {f" | Exit Trigger={html.escape(str(ec.get('exit_trigger')))}" if ec.get('exit_trigger') else ""}
                        </div>
                        """
                    )

                    existing_notes = d.get("notes", "")
                    new_notes = st.text_area(
                        "Trade Notes",
                        value=existing_notes,
                        key=f"journal_notes_{actual_idx}",
                        placeholder="Why did you take this trade? What did you learn?",
                        height=80,
                        label_visibility="collapsed",
                    )
                with col_d2:
                    st.write("")
                    if st.button("💾 Save", key=f"save_journal_{actual_idx}", width="stretch", type="primary"):
                        ok, msg = engine.update_trade_notes(actual_idx, new_notes)
                        if ok:
                            st.success("Saved!")
                            st.rerun()
                        else:
                            st.error(msg)

    section_divider()

    # CSV Export
    section_header("📥 Export Data")
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            label="📊 Download Trades CSV",
            data=engine.export_trades_csv(),
            file_name=f"aim_agent_trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
        )
    with col_exp2:
        st.download_button(
            label="📈 Download Positions CSV",
            data=engine.export_positions_csv(),
            file_name=f"aim_agent_positions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
        )
