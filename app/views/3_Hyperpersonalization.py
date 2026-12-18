"""Hyperpersonalization insight panel, segments, offers, stock-aware targeting."""
from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import streamlit as st  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import theme as T  # noqa: E402
from lib import ui  # noqa: E402

SEG_NAMES = {
    "SEG-TRENDSETTER": "Trendsetters", "SEG-VALUE": "Value Seekers",
    "SEG-PREMIUM": "Premium Loyalists", "SEG-BASICS": "Everyday Basics",
    "SEG-OCCASION": "Occasion Shoppers", "SEG-NEW": "New & Curious",
}

ui.setup_page("Hyperpersonalization")
ui.sidebar_brand()
ui.hero("Hyperpersonalization Insight",
        "Audience segments, propensity and stock-aware offer targeting, so activation "
        "never promotes what can't be fulfilled.")

REGIONS = ["All", "Iberia", "Northern Europe", "Southern Europe", "Americas", "APAC"]
region = st.selectbox("Region focus", REGIONS)
region_arg = None if region == "All" else region

segs = da.persona_segments(region=region_arg)

c1, c2 = st.columns([3, 2])
with c1:
    st.markdown("##### Segment funnel, conversion by audience")
    if len(segs):
        s = segs.copy()
        s["Segment"] = s["segment_id"].map(lambda x: SEG_NAMES.get(x, x))
        s = s.sort_values("conversion_rate", ascending=False)
        ui.bar_chart(s, "Segment", "conversion_rate", height=320)
with c2:
    st.markdown("##### Segment scale")
    if len(segs):
        s2 = segs.copy()
        s2["Segment"] = s2["segment_id"].map(lambda x: SEG_NAMES.get(x, x))
        ui.bar_chart(s2.sort_values("views", ascending=False), "Segment", "views",
                     height=320, horizontal=True)

st.markdown("##### Segment × brand affinity, propensity matrix")
sb = da.segment_brand()
if len(sb):
    piv = sb.pivot_table(index="segment_id", columns="brand_affinity",
                         values="propensity_score", aggfunc="mean")
    piv.index = [SEG_NAMES.get(i, i) for i in piv.index]
    piv.columns = [T.brand_name(c) for c in piv.columns]

    # matplotlib-free heat styling: interpolate the accent color by cell value.
    vmin, vmax = float(piv.min().min()), float(piv.max().max())
    span = (vmax - vmin) or 1.0

    def _cell_style(v):
        try:
            a = 0.10 + 0.75 * (float(v) - vmin) / span
        except (TypeError, ValueError):
            a = 0.0
        return f"background-color: rgba(56,189,248,{a:.3f}); color: {T.TEXT_PRIMARY};"

    styled = piv.style.format("{:.2f}").map(_cell_style)
    st.dataframe(styled, use_container_width=True)

st.markdown("##### 🎯 Stock-aware offer candidates")
st.caption("The activation engine only surfaces SKUs that are **high-margin AND in healthy stock**, "
           "so we never drive demand to an out-of-stock item.")
offers = da.stock_aware_offers(region=region_arg)
if len(offers):
    o = offers.copy()
    o["brand"] = o["brand"].map(T.brand_name)
    o = o.rename(columns={"gross_margin_pct": "margin", "available_to_promise": "ATP"})
    ui.styled_table(o, height=320)

st.markdown(T.action(
    "Retarget Premium Loyalists with in-stock, high-margin Nimbus knitwear",
    "Conversion for this segment dipped in the last day while traffic held. Serve the "
    "stock-aware offer set above via APP-EU with a loyalty incentive to recover the funnel."),
    unsafe_allow_html=True)

ui.timing_footer()
