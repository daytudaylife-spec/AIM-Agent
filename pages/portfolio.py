"""Portfolio page — open positions, true mark-to-market equity curve, exit review."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.market_data import get_current_price
from core.ui_components import (
    PLOTLY_CONFIG,
    empty_state,
    metric_grid,
    page_header,
    section_divider,
    section_header,
)


def _compute_portfolio_equity_series(trades, total_deposited, current_portfolio_value):
    """
    Reconstruct portfolio equity over time: cash + open cost-basis holdings at each trade,
    capped with current live mark-to-market net worth.
    """
    if not trades:
        return []

    cash_bal = float(total_deposited)
    open_cost = {}
    points = []
    for t in trades:
        sym = t.get("symbol", "")
        if t.get("type") == "BUY":
            cost = float(t.get("total", 0.0))
            txn = float(t.get("txn_cost", 0.0))
            cash_bal -= cost + txn
            open_cost[sym] = open_cost.get(sym, 0.0) + cost
        elif t.get("type") == "SELL":
            proceeds = float(t.get("total", 0.0))
            txn = float(t.get("txn_cost", 0.0))
            cash_bal += proceeds - txn
            open_cost.pop(sym, None)

        equity = cash_bal + sum(open_cost.values())
        points.append({
            "date": str(t.get("date", ""))[:19],
            "equity": round(equity, 2),
        })

    points.append({"date": "Live Now", "equity": round(current_portfolio_value, 2)})
    return points


def render(engine, push_notification):
    """Render the responsive Portfolio page."""
    page_header(
        "📈 Virtual Portfolio (Paper Trading)",
        "Live mark-to-market positions, trailing stops, equity progression & manual exits",
    )

    positions = engine.get_open_positions()
    if not positions:
        empty_state("📭", "No open positions yet. Enable Auto Trade or Paper Buy from Dashboard.")
        return

    current_prices = {}
    for symbol in list(positions.keys()):
        price = get_current_price(symbol)
        if price:
            current_prices[symbol] = price

    engine.update_position_prices(current_prices)
    wallets = engine.get_wallets()
    positions = engine.get_open_positions()

    pnl_class = "success" if wallets["gains"] >= 0 else "danger"
    metric_grid([
        {"label": "Cash Wallet", "value": f"₹{wallets['cash']:,.2f}"},
        {"label": "Invested Wallet", "value": f"₹{wallets['invested']:,.2f}", "value_class": "accent"},
        {"label": "Total Gains", "value": f"₹{wallets['gains']:,.2f}", "value_class": pnl_class},
        {"label": "Net Portfolio", "value": f"₹{wallets['total_portfolio']:,.2f}"},
    ])

    section_divider()
    section_header("Open Positions")

    pos_data = []
    for symbol, pos in positions.items():
        price = current_prices.get(symbol, pos.get("entry_price", 0))
        market_value = pos["quantity"] * price
        invested = pos.get("invested_amount", pos["quantity"] * pos["entry_price"])
        unrealized_pnl = market_value - invested
        ts = pos.get("trailing_stop")
        if ts is not None and isinstance(ts, (int, float)):
            ts_badge = f"₹{ts} ({'Above ✅' if price >= ts else 'Below ⚠️'})"
        else:
            ts_badge = "N/A"
        pos_data.append({
            "Symbol": symbol,
            "Qty": pos["quantity"],
            "Entry": f"₹{pos['entry_price']}",
            "Current": f"₹{price:.2f}",
            "Invested": f"₹{invested:,.2f}",
            "Value": f"₹{market_value:,.2f}",
            "Unrealized P&L": f"₹{unrealized_pnl:,.2f}",
            "Stop Loss": f"₹{pos.get('stop_loss', 'N/A')}",
            "Trailing Stop": ts_badge,
            "Status": pos.get("status", "OPEN"),
        })
    st.dataframe(pd.DataFrame(pos_data), width="stretch")

    # Manual Close Any Open Position
    section_divider()
    section_header("Manage & Close Open Positions")
    for symbol, pos in list(positions.items()):
        price = current_prices.get(symbol, pos.get("entry_price", 0))
        invested = pos.get("invested_amount", pos["quantity"] * pos["entry_price"])
        unrealized = round(pos["quantity"] * price - invested, 2)
        with st.expander(f"{symbol} — Qty {pos['quantity']} @ ₹{pos['entry_price']} (Live ₹{price:.2f} | P&L ₹{unrealized:,.2f})"):
            col1, col2 = st.columns([2, 1])
            with col1:
                exit_notes = st.text_input("Exit Notes (optional)", key=f"exit_notes_{symbol}", placeholder="Reason for exit...")
            with col2:
                st.write("")
                if st.button(f"Sell {symbol} @ ₹{price:.2f}", key=f"manual_sell_{symbol}", type="primary", width="stretch"):
                    ok, msg = engine.sell_position(symbol, price=price, reason="Manual Exit", notes=exit_notes)
                    if ok:
                        st.success(msg)
                        push_notification(f"Manual Sell: {symbol} @ ₹{price:.2f}", kind="info")
                        st.rerun()
                    else:
                        st.error(msg)

    # Portfolio Equity Curve
    section_divider()
    section_header("📊 Portfolio Equity Curve")
    trades = engine.get_trade_history()
    equity_points = _compute_portfolio_equity_series(
        trades, wallets["total_deposited"], wallets["total_portfolio"]
    )
    if equity_points:
        eq_df = pd.DataFrame(equity_points)
        fig_eq = go.Figure()
        fig_eq.add_trace(
            go.Scatter(
                x=eq_df["date"],
                y=eq_df["equity"],
                mode="lines+markers",
                name="Portfolio Equity",
                line=dict(color="#10b981", width=3),
                marker=dict(size=6, color="#38bdf8"),
            )
        )
        fig_eq.update_layout(
            title=dict(text="Net Portfolio Equity (Cash + Holdings)", font=dict(size=12, color="#94a3b8")),
            xaxis_title="Timeline",
            yaxis_title="Equity (₹)",
            height=330,
            margin=dict(t=44, b=24, l=16, r=16),
            hovermode="x unified",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8"),
        )
        st.plotly_chart(fig_eq, width="stretch", config=PLOTLY_CONFIG)

    # Stop Loss Exit Alerts
    section_divider()
    section_header("🛡️ Stop-Loss & Trailing-Stop Watch")
    exit_candidates = []
    for symbol, pos in positions.items():
        price = current_prices.get(symbol)
        sl = pos.get("stop_loss")
        ts = pos.get("trailing_stop")
        exit_price = max(sl, ts) if (sl is not None and ts is not None) else (sl if sl is not None else ts)
        if price and exit_price and price <= exit_price:
            exit_candidates.append(symbol)

    if exit_candidates:
        st.warning(f"Stop loss triggered: {', '.join(exit_candidates)}")
        for symbol in exit_candidates:
            if st.button(f"Exit {symbol} Now", key=f"exit_{symbol}", width="stretch"):
                price = current_prices.get(symbol, positions[symbol]["entry_price"])
                ok, msg = engine.sell_position(symbol, price=price, reason="Stop Loss Hit")
                if ok:
                    st.success(msg)
                    push_notification(f"Sell: {symbol} @ ₹{price} (Stop Loss)", kind="warning")
                    st.rerun()
                else:
                    st.error(msg)
    else:
        st.info("All open positions are above their stop-loss and trailing-stop levels.")
