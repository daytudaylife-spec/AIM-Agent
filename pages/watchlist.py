"""Watchlist page — manual symbols + autonomous geopolitics-driven discoveries."""
import streamlit as st

from config import DEFAULT_WATCHLIST
from core.app_helpers import load_watchlist, save_watchlist
from core.ui_components import empty_state, metric_grid, page_header, section_divider, section_header


def render(push_notification):
    """Render the responsive Watchlist page."""
    page_header(
        "📋 Autonomous & Manual Watchlist",
        "Manual pins + top market candidates automatically promoted from full-market geopolitics scans",
    )

    watchlist = load_watchlist()
    auto_count = sum(1 for w in watchlist if w.get("auto_added"))
    manual_count = len(watchlist) - auto_count
    metric_grid(
        [
            {"label": "Total Symbols", "value": str(len(watchlist))},
            {"label": "Manual Pinned", "value": str(manual_count), "value_class": "accent"},
            {"label": "🤖 Auto-Discovered", "value": str(auto_count), "value_class": "success"},
        ],
        columns_desktop=3,
    )

    with st.form("add_watchlist_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            new_symbol = st.text_input("Symbol (e.g., RELIANCE.NS, BTC-USD, AAPL)")
        with col2:
            new_name = st.text_input("Name")
        with col3:
            new_cat = st.selectbox(
                "Category",
                ["Large Cap", "ETF", "Gold ETF", "Penny/Small Cap", "Cryptocurrency", "US Large Cap"],
            )
        submitted = st.form_submit_button("Add to Watchlist", type="primary", width="stretch")
        if submitted and new_symbol:
            sym_clean = new_symbol.strip().upper()
            if any(w["symbol"] == sym_clean for w in watchlist):
                st.error("Symbol already exists")
            else:
                watchlist.append({
                    "symbol": sym_clean,
                    "name": new_name.strip(),
                    "category": new_cat,
                    "auto_added": False,
                })
                save_watchlist(watchlist)
                st.success(f"Added {sym_clean}")
                st.rerun()

    section_divider()
    col_h1, col_h2 = st.columns([3, 1])
    with col_h1:
        section_header(f"Current Watchlist ({len(watchlist)} symbols)")
    with col_h2:
        if st.button("Reset to Defaults", width="stretch"):
            save_watchlist(DEFAULT_WATCHLIST)
            st.success("Watchlist reset to defaults.")
            st.rerun()

    if not watchlist:
        empty_state("📋", "Watchlist is empty. Add a symbol or reset to defaults.")
        return

    for i, item in enumerate(watchlist):
        col1, col2, col3 = st.columns([3.2, 2.3, 1])
        with col1:
            source_tag = "🤖 Auto" if item.get("auto_added") else "👤 Manual"
            st.markdown(f"**{item['symbol']}** — {item.get('name', '')} `[{source_tag}]`")
            if item.get("added_reason"):
                st.caption(f"{item['added_reason']} ({item.get('added_at', '')})")
        with col2:
            st.write(item.get("sector") or item.get("category", ""))
        with col3:
            if st.button("Remove", key=f"rem_{i}", width="stretch"):
                watchlist.pop(i)
                save_watchlist(watchlist)
                st.rerun()
