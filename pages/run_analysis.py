"""Run Analysis page — full-market or segment scan via ScanService with visual charts."""
import streamlit as st

from core.app_helpers import load_notifications, load_settings, load_watchlist
from core.geopolitics import refresh_geopolitics
from core.market_discovery import get_geopolitics_sector_plan
from core.ui_components import (
    empty_state,
    metric_grid,
    page_header,
    render_signal_chart,
    section_divider,
    section_header,
)


def render(engine, scan_service, geo_data, push_notification, last_scan_results):
    """Render the responsive Run Analysis page."""
    page_header(
        "🔍 Full-Market Intelligence Scanner",
        "Geopolitics-aligned discovery across NSE, ETFs, Gold, Crypto & US Tech + Technical Scoring",
    )

    settings = load_settings()
    watchlist = load_watchlist()
    geo = st.session_state.get("geo_data") or refresh_geopolitics()
    st.session_state["geo_data"] = geo
    geo_plan = get_geopolitics_sector_plan(geo)

    st.info(
        f"🌍 **Geopolitics Regime:** `{geo_plan['regime']}` (Score: `{geo.get('score', 0)}/10`) • "
        f"**Favored Sectors:** {', '.join(geo_plan['favored_sectors'][:4])}"
    )

    categories = ["Complete Market Universe", "Watchlist Only"] + sorted(
        {w.get("category", "Other") for w in watchlist if w.get("category")}
    )
    default_idx = 0 if settings.get("auto_market_discovery", True) else 1
    col_f1, col_f2 = st.columns([2, 1])
    with col_f1:
        selected_scope = st.selectbox("Scan Scope", categories, index=default_idx)
    with col_f2:
        st.write("")
        scan_clicked = st.button("🔍 Scan Market Now", type="primary", width="stretch")

    if scan_clicked:
        with st.spinner(f"Scanning ({selected_scope})..."):
            only_open = settings.get("scan_mode", "active_markets") != "all_24_7"
            if selected_scope == "Complete Market Universe":
                all_results, new_geo = scan_service.run_scan_cycle(
                    auto_trade=None, discover_market=True, trade_open_markets_only=only_open
                )
            elif selected_scope == "Watchlist Only":
                all_results, new_geo = scan_service.run_scan_cycle(
                    auto_trade=None, items=watchlist, trade_open_markets_only=only_open
                )
            else:
                filtered = [w for w in watchlist if w.get("category") == selected_scope]
                all_results, new_geo = scan_service.run_scan_cycle(
                    auto_trade=None, items=filtered, trade_open_markets_only=only_open
                )
            st.session_state["last_scan_results"] = all_results
            st.session_state["geo_data"] = new_geo
            st.session_state["agent_notifications"] = load_notifications([])[-50:]
        st.success(f"Scanned {len(all_results)} assets.")
        st.rerun()

    results = st.session_state.get("last_scan_results", last_scan_results) or []
    section_divider()

    if not results:
        empty_state("🔍", "No scan results yet. Click 'Scan Market Now' above.")
        return

    # Sort BUY CANDIDATE & highest conviction setups first
    sorted_results = sorted(
        results,
        key=lambda r: (
            r.get("signal") == "BUY CANDIDATE",
            r.get("signal") == "WATCH",
            r.get("score", 0),
        ),
        reverse=True,
    )

    section_header(f"Analyzed Market Assets ({len(sorted_results)})")
    for r in sorted_results:
        sym = r.get("symbol", "")
        sig = r.get("signal", "WAIT")
        cat = r.get("sector") or r.get("category", "")
        header_suffix = f" ({cat})" if cat else ""
        with st.expander(f"{sym} — {sig} | Score {r.get('score', 0)}{header_suffix}", expanded=False):
            if r.get("price") is not None:
                render_signal_chart(sym, r)

            metric_grid(
                [
                    {"label": "Price", "value": f"₹{r.get('price')}" if r.get("price") is not None else "N/A"},
                    {"label": "RSI (14)", "value": str(r.get("rsi"))},
                    {"label": "ADX / VWAP", "value": f"{r.get('adx')} / {r.get('vwap')}"},
                    {"label": "EMA 20 / 50", "value": f"{r.get('ema20')} / {r.get('ema50')}"},
                    {"label": "ATR (14)", "value": str(r.get("atr"))},
                    {"label": "Stop Loss", "value": f"₹{r.get('stop_loss')}" if r.get("stop_loss") is not None else "N/A", "value_class": "danger"},
                    {"label": "Target", "value": f"₹{r.get('target_price')}" if r.get("target_price") is not None else "N/A", "value_class": "success"},
                    {"label": "R:R Ratio", "value": f"{r.get('risk_reward_ratio', 0):.2f}:1"},
                ],
                columns_desktop=4,
            )
            st.caption(
                f"Support: ₹{r.get('support')} | Resistance: ₹{r.get('resistance')} | "
                f"Score: {r.get('score')} (Geo Sector Bonus: {r.get('geo_sector_bonus', 0):+d}) | "
                f"Strength: {r.get('signal_strength', 0)}/100"
            )
            st.markdown("**Signal Breakdown:**")
            for reason in r.get("reasons", []):
                st.write(f"• {reason}")
