"""Analytics page — performance by symbol, win rate chart."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.ui_components import (
    PLOTLY_CONFIG,
    empty_state,
    metric_grid,
    page_header,
    section_divider,
    section_header,
)


def render(engine, push_notification):
    """Render the responsive Analytics page."""
    page_header(
        "📉 Performance Analytics",
        "Analyze closed paper-trade performance by symbol and win rate",
    )

    trades = engine.get_trade_history()
    sell_trades = [t for t in trades if t.get("type") == "SELL"]
    if not sell_trades:
        empty_state("📭", "No closed trades yet. Complete paper trades to view symbol analytics.")
        return

    symbol_stats = {}
    for t in sell_trades:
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

    for s in symbol_stats.values():
        s["win_rate"] = round((s["wins"] / s["trades"]) * 100, 1) if s["trades"] > 0 else 0.0
        s["avg_pnl"] = round(s["total_pnl"] / s["trades"], 2)

    sorted_symbols = sorted(symbol_stats.items(), key=lambda x: x[1]["total_pnl"], reverse=True)

    total_trades = sum(s["trades"] for s in symbol_stats.values())
    total_wins = sum(s["wins"] for s in symbol_stats.values())
    total_pnl_all = sum(s["total_pnl"] for s in symbol_stats.values())
    overall_win_rate = round((total_wins / total_trades) * 100, 1) if total_trades > 0 else 0.0
    best_sym = sorted_symbols[0][0] if sorted_symbols else "—"

    metric_grid([
        {"label": "Closed Trades", "value": str(total_trades)},
        {
            "label": "Win Rate",
            "value": f"{overall_win_rate}%",
            "value_class": "success" if overall_win_rate >= 50 else "warning",
        },
        {
            "label": "Total Realized P&L",
            "value": f"₹{total_pnl_all:,.2f}",
            "value_class": "success" if total_pnl_all >= 0 else "danger",
        },
        {"label": "Top Symbol", "value": best_sym},
    ])

    section_divider()
    section_header("Symbol Performance Breakdown")

    perf_data = [
        {
            "Symbol": sym,
            "Trades": stats["trades"],
            "Wins": stats["wins"],
            "Losses": stats["losses"],
            "Win Rate %": stats["win_rate"],
            "Total P&L": f"₹{stats['total_pnl']:,.2f}",
            "Avg P&L": f"₹{stats['avg_pnl']:,.2f}",
        }
        for sym, stats in sorted_symbols
    ]
    st.dataframe(pd.DataFrame(perf_data), width="stretch")

    section_divider()
    section_header("Win Rate by Symbol")

    chart_data = pd.DataFrame(
        [{"Symbol": sym, "Win Rate": stats["win_rate"]} for sym, stats in sorted_symbols]
    ).sort_values("Win Rate", ascending=True)

    fig_bar = go.Figure(
        data=[
            go.Bar(
                x=chart_data["Win Rate"],
                y=chart_data["Symbol"],
                orientation="h",
                marker_color=["#22c55e" if x >= 50 else "#ef4444" for x in chart_data["Win Rate"]],
                text=[f"{x}%" for x in chart_data["Win Rate"]],
                textposition="auto",
            )
        ]
    )
    fig_bar.update_layout(
        title=dict(text="Win Rate % by Symbol", font=dict(size=12, color="#94a3b8")),
        height=max(260, 44 * len(chart_data) + 90),
        margin=dict(t=44, b=24, l=16, r=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#94a3b8"),
        xaxis=dict(title="Win Rate %", range=[0, 100]),
        yaxis=dict(automargin=True),
    )
    st.plotly_chart(fig_bar, width="stretch", config=PLOTLY_CONFIG)
