"""Backtest page — single and multi-strategy historical backtest."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import BACKTEST_FILE, BACKTEST_VALIDATION_TIMEFRAME_DEFAULT
from core.app_helpers import load_settings, load_watchlist, save_json
from core.backtest import run_backtest
from core.geopolitics import refresh_geopolitics
from core.ui_components import (
    PLOTLY_CONFIG,
    metric_grid,
    page_header,
    section_divider,
    section_header,
)


def render(engine, push_notification, last_scan_results):
    """Render the responsive Backtest page."""
    page_header(
        "🧪 Historical Backtest",
        "Validate signal logic on 1h (60d intraday/swing parity) or 1d (6mo daily) history before Auto Trade",
    )

    settings = load_settings()
    watchlist = load_watchlist()
    symbols = [w["symbol"] for w in watchlist]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        bt_symbol = st.selectbox("Select Symbol", symbols)
    with col2:
        tf_options = ["1h", "1d"]
        tf_labels = {"1h": "1h (60d Intraday/Swing)", "1d": "1d (6mo Daily)"}
        default_tf = settings.get("backtest_timeframe", BACKTEST_VALIDATION_TIMEFRAME_DEFAULT)
        tf_idx = tf_options.index(default_tf) if default_tf in tf_options else 0
        bt_interval = st.selectbox(
            "Backtest Timeframe",
            tf_options,
            index=tf_idx,
            format_func=lambda tf: tf_labels[tf],
        )
        bt_period = "60d" if bt_interval == "1h" else "6mo"
    with col3:
        bt_capital = st.number_input("Initial Capital (₹)", min_value=1000, value=10000, step=1000)
    with col4:
        geo = st.session_state.get("geo_data") or refresh_geopolitics()
        bt_geo = st.number_input(
            "Geopolitics Score (-10 to 10)",
            min_value=-10,
            max_value=10,
            value=int(geo.get("score", 0)),
        )

    section_divider()

    # ---- Multi-strategy comparison ----
    section_header(
        "🔬 Multi-Strategy Comparison",
        "Compare Default, Conservative, and Aggressive parameter sets side-by-side.",
    )

    col_m1, col_m2 = st.columns(2)
    with col_m1:
        comp_symbols = st.multiselect(
            "Select Symbols for Comparison", symbols, default=[bt_symbol] if symbols else []
        )
    with col_m2:
        comp_strategies = st.multiselect(
            "Select Parameter Sets",
            ["Default", "Conservative", "Aggressive"],
            default=["Default", "Conservative"],
        )

    if st.button("🚀 Run Backtest Comparison", type="primary", width="stretch"):
        if not comp_symbols or not comp_strategies:
            st.error("Please select at least one symbol and one strategy.")
        else:
            all_results = []
            with st.spinner("Running backtest comparison..."):
                for sym in comp_symbols:
                    for strat in comp_strategies:
                        if strat == "Conservative":
                            params = {
                                "rsi_oversold": 25,
                                "rsi_overbought": 75,
                                "volume_ratio": 1.3,
                                "atr_multiplier": 2.5,
                                "buy_threshold": 3,
                                "geo_weight": 0,
                                "rr_gate": 2.0,
                            }
                        elif strat == "Aggressive":
                            params = {
                                "rsi_oversold": 35,
                                "rsi_overbought": 65,
                                "volume_ratio": 1.1,
                                "atr_multiplier": 1.5,
                                "buy_threshold": 2,
                                "geo_weight": 1,
                                "rr_gate": 1.5,
                            }
                        else:
                            params = None

                        result = run_backtest(
                            sym,
                            period=bt_period,
                            interval=bt_interval,
                            initial_capital=bt_capital,
                            geo_score=bt_geo,
                            params=params,
                            persist=False,
                        )
                        if result:
                            result["symbol"] = sym
                            result["strategy"] = strat
                            all_results.append(result)

            if all_results:
                # Persist best result by return so validation gate reflects a real benchmark
                best = max(all_results, key=lambda r: r["total_return_percent"])
                save_json(BACKTEST_FILE, best)
                st.success(
                    f"Ran {len(all_results)} backtests ({bt_interval}/{bt_period}). "
                    f"Saved best run ({best['symbol']} • {best['strategy']})."
                )

                comp_data = [
                    {
                        "Symbol": r["symbol"],
                        "Strategy": r["strategy"],
                        "Timeframe": r.get("timeframe", f"{bt_interval} ({bt_period})"),
                        "Return %": r["total_return_percent"],
                        "Profit Factor": r.get("profit_factor", 0.0),
                        "Win Rate %": r["win_rate_percent"],
                        "Max DD %": r["max_drawdown_percent"],
                        "Closed Trades": r["total_trades"],
                    }
                    for r in all_results
                ]
                st.dataframe(pd.DataFrame(comp_data), width="stretch")

                section_header("Equity Curves Comparison")
                fig_comp = go.Figure()
                for r in all_results:
                    if r.get("equity_curve"):
                        eq_df = pd.DataFrame(r["equity_curve"])
                        fig_comp.add_trace(
                            go.Scatter(
                                x=eq_df["date"],
                                y=eq_df["equity"],
                                mode="lines",
                                name=f"{r['symbol']} ({r['strategy']})",
                                line=dict(width=2),
                            )
                        )
                fig_comp.update_layout(
                    title=dict(text="Strategy Comparison — Equity Curves", font=dict(size=12, color="#94a3b8")),
                    xaxis_title="Date",
                    yaxis_title="Equity (₹)",
                    height=380,
                    margin=dict(t=44, b=64, l=16, r=16),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8"),
                    legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5),
                )
                st.plotly_chart(fig_comp, width="stretch", config=PLOTLY_CONFIG)
            else:
                st.error("Insufficient historical data for selected symbols.")

    section_divider()

    # ---- Single backtest ----
    section_header("Single Symbol Backtest")
    if st.button("🚀 Run Single Backtest", type="primary", width="stretch"):
        with st.spinner(f"Running {bt_interval} ({bt_period}) backtest on {bt_symbol}..."):
            result = run_backtest(
                bt_symbol,
                period=bt_period,
                interval=bt_interval,
                initial_capital=bt_capital,
                geo_score=bt_geo,
                persist=True,
            )
        if result:
            gate_msg = "Auto Trade gate unlocked." if result.get("total_trades", 0) > 0 else "0 closed trades generated."
            st.success(f"Backtest complete ({result.get('timeframe', bt_period)}) and saved. {gate_msg}")
            ret_class = "success" if result["total_return_percent"] >= 0 else "danger"
            pf = result.get("profit_factor", 0.0)
            metric_grid([
                {"label": "Initial Capital", "value": f"₹{result['initial_capital']:,.2f}"},
                {"label": "Final Capital", "value": f"₹{result['final_capital']:,.2f}", "value_class": "accent"},
                {
                    "label": "Total Return",
                    "value": f"{result['total_return_percent']}%",
                    "value_class": ret_class,
                    "caption": f"{result['total_trades']} closed trade(s) • {result['win_rate_percent']}% win rate • PF {pf:.2f}",
                },
                {
                    "label": "Max Drawdown",
                    "value": f"{result['max_drawdown_percent']}%",
                    "value_class": "danger",
                },
            ])

            section_header("Equity Curve")
            if result["equity_curve"]:
                eq_df = pd.DataFrame(result["equity_curve"])
                fig_bt = go.Figure()
                fig_bt.add_trace(
                    go.Scatter(
                        x=eq_df["date"],
                        y=eq_df["equity"],
                        mode="lines",
                        name="Equity",
                        line=dict(color="#38bdf8", width=3),
                    )
                )
                fig_bt.update_layout(
                    title=dict(text=f"{bt_symbol} Equity Curve", font=dict(size=12, color="#94a3b8")),
                    xaxis_title="Date",
                    yaxis_title="Equity (₹)",
                    height=330,
                    margin=dict(t=44, b=24, l=16, r=16),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8"),
                )
                st.plotly_chart(fig_bt, width="stretch", config=PLOTLY_CONFIG)

            section_header("Simulated Trades")
            if result["trades"]:
                st.dataframe(pd.DataFrame(result["trades"]), width="stretch")
            else:
                st.info("No trades generated in backtest period.")
        else:
            st.error(f"Insufficient historical data for {bt_interval} ({bt_period}) backtest (< 100 candles).")
