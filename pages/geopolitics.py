"""Geopolitics page — RSS sentiment, manual override, headlines."""
import streamlit as st

from core.geopolitics import refresh_geopolitics, set_manual_sentiment
from core.ui_components import metric_grid, page_header, section_divider, section_header


def render(push_notification):
    """Render the responsive Geopolitics page."""
    page_header(
        "🌍 Geopolitics Sentiment Analyzer",
        "Refreshes free RSS financial news headlines and combines with your manual outlook",
    )

    geo = st.session_state.get("geo_data") or refresh_geopolitics()
    st.session_state["geo_data"] = geo

    score = geo.get("score", 0)
    score_cls = "success" if score >= 3 else ("danger" if score <= -3 else "warning")
    metric_grid(
        [
            {"label": "Current Sentiment", "value": str(geo.get("sentiment", "Neutral"))},
            {"label": "Sentiment Score", "value": f"{score} / 10", "value_class": score_cls},
            {"label": "Last Refresh", "value": str(geo.get("last_refresh", "N/A"))[:16]},
        ],
        columns_desktop=3,
    )

    if st.button("🔄 Refresh Headlines Now", type="primary", width="stretch"):
        geo = refresh_geopolitics()
        st.session_state["geo_data"] = geo
        st.success("Refreshed.")
        st.rerun()

    section_divider()
    section_header("Set Manual Sentiment")
    options = ["Neutral", "Bullish", "Bearish"]
    current_sent = geo.get("sentiment", "Neutral")
    idx = options.index(current_sent) if current_sent in options else 0
    col1, col2 = st.columns([2, 1])
    with col1:
        manual = st.selectbox("Your Geopolitical View", options, index=idx)
    with col2:
        st.write("")
        if st.button("Apply Manual Sentiment", type="primary", width="stretch"):
            set_manual_sentiment(manual)
            geo = refresh_geopolitics()
            st.session_state["geo_data"] = geo
            st.success(f"Manual sentiment set to {manual}.")
            st.rerun()

    section_divider()
    section_header("Recent News Headlines (Free RSS)")
    if geo.get("headlines"):
        for h in geo["headlines"]:
            st.write(h)
    else:
        st.info("No headlines fetched. RSS feeds may be temporarily unavailable; using manual sentiment.")

    section_divider()
    section_header("Score Factors")
    for r in geo.get("reasons", []):
        st.write(f"• {r}")
