"""Wallet page — 3-wallet balances, daily credit, auto trade toggle."""
from pathlib import Path

import streamlit as st

from config import BACKTEST_FILE, REQUIRE_BACKTEST_VALIDATION_DEFAULT
from core.app_helpers import is_backtest_validated, load_settings, save_settings
from core.ui_components import metric_grid, page_header, section_divider, section_header


def render(engine, push_notification):
    """Render the responsive Wallet page."""
    settings = load_settings()

    page_header(
        "💰 Three-Wallet System",
        "Cash → Invested → Gains • Virtual Paper Trading Ledger",
    )

    section_header("Daily Auto Credit")
    col1, col2 = st.columns([2, 1])
    with col1:
        contrib = st.number_input(
            "Daily Contribution (₹)",
            min_value=0.0,
            value=float(settings.get("daily_contribution", 1000.0)),
            step=100.0,
        )
    with col2:
        st.write("")
        if st.button("Add Today's Contribution Now", type="primary", width="stretch"):
            settings["daily_contribution"] = contrib
            save_settings(settings)
            engine.portfolio["daily_contribution"] = contrib
            amt, msg = engine.add_daily_contribution(contrib)
            if amt > 0:
                engine.save()
                st.success(msg)
                push_notification(msg, kind="success")
            else:
                engine.save()
                st.info(msg)
            st.rerun()

    section_divider()

    wallets = engine.get_wallets()
    section_header("Wallet Balances")
    pnl_class = "success" if wallets["gains"] >= 0 else "danger"
    metric_grid([
        {
            "label": "💰 Cash Wallet",
            "value": f"₹{wallets['cash']:,.2f}",
            "caption": "Available for new investments",
        },
        {
            "label": "📈 Invested Wallet",
            "value": f"₹{wallets['invested']:,.2f}",
            "value_class": "accent",
            "caption": "Principal locked in open positions",
        },
        {
            "label": "💎 Gains Wallet",
            "value": f"₹{wallets['gains']:,.2f}",
            "value_class": pnl_class,
            "caption": f"Realized ₹{wallets['realized_gains']:,.2f} + Unrealized ₹{wallets['unrealized_gains']:,.2f}",
        },
        {
            "label": "🏦 Net Portfolio",
            "value": f"₹{wallets['total_portfolio']:,.2f}",
            "caption": f"Total deposited ₹{wallets['total_deposited']:,.2f}",
        },
    ])

    section_divider()

    section_header("Auto Trade Controls")
    current_auto_trade = bool(engine.portfolio.get("auto_trade_enabled", False))
    require_bt = bool(
        settings.get("require_backtest_validation", REQUIRE_BACKTEST_VALIDATION_DEFAULT)
    )
    backtest_exists = is_backtest_validated()

    auto_trade = st.toggle(
        f"Enable Auto Buy (₹{settings.get('auto_debit', 500.0):,.0f} per stock)",
        value=current_auto_trade,
    )
    if auto_trade != current_auto_trade:
        if auto_trade and require_bt and not backtest_exists:
            st.warning(
                "⚠️ Backtest validation required: Run a backtest on the **Backtest** page before enabling Auto Trade."
            )
        else:
            engine.set_auto_trade(auto_trade)
            settings["auto_trade"] = auto_trade
            save_settings(settings)
            st.success(f"Auto trade {'enabled' if auto_trade else 'disabled'}.")
            st.rerun()

    st.caption(
        "When enabled, the autonomous agent debits your configured allocation from Cash Wallet on qualified BUY CANDIDATE signals."
    )
