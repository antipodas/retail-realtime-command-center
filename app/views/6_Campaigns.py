"""Campaign activation performance."""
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

SEG_NAMES = {"SEG-TRENDSETTER": "Trendsetters", "SEG-VALUE": "Value Seekers",
             "SEG-PREMIUM": "Premium Loyalists", "SEG-BASICS": "Everyday Basics",
             "SEG-OCCASION": "Occasion Shoppers", "SEG-NEW": "New & Curious"}

ui.setup_page("Campaigns")
ui.sidebar_brand()
ui.hero("Campaign Activation",
        "Exposure → conversion by audience and channel, benchmarked against each "
        "campaign type so underperformers surface instantly.")

perf = da.campaign_perf()
aud = da.campaign_by_audience()

if len(perf):
    total_rev = perf["attributed_revenue"].sum()
    under = perf[perf["performance_flag"] == "underperforming"]
    avg_cvr = perf["cvr"].mean()
    ui.kpi_row([
        {"label": "Attributed revenue", "value": ui.money(total_rev), "direction": "up"},
        {"label": "Active campaigns", "value": str(len(perf)), "direction": "flat"},
        {"label": "Avg CVR", "value": ui.pct(avg_cvr), "direction": "flat"},
        {"label": "Underperforming", "value": str(len(under)),
         "delta": "needs attention", "direction": "down"},
    ])

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

c1, c2 = st.columns(2)
with c1:
    st.markdown("##### Conversion by audience")
    if len(aud):
        a = aud.copy()
        a["Audience"] = a["audience_segment"].map(lambda x: SEG_NAMES.get(x, x))
        ui.bar_chart(a.sort_values("cvr", ascending=False), "Audience", "cvr", height=320)
with c2:
    st.markdown("##### Revenue by audience")
    if len(aud):
        a2 = aud.copy()
        a2["Audience"] = a2["audience_segment"].map(lambda x: SEG_NAMES.get(x, x))
        ui.bar_chart(a2.sort_values("revenue", ascending=False), "Audience", "revenue",
                     height=320, horizontal=True)

if len(perf) and len(perf[perf["performance_flag"] == "underperforming"]):
    st.markdown("##### 🚩 Underperformers")
    for _, r in perf[perf["performance_flag"] == "underperforming"].iterrows():
        vs = r.get("cvr_vs_type_pct", 0)
        st.markdown(T.alert(
            "warning", f"{r['campaign_id']} · {r['campaign_type']}",
            f"CVR {100*r['cvr']:.2f}%, {abs(100*vs):.0f}% below its type benchmark for "
            f"{SEG_NAMES.get(r['audience_segment'], r['audience_segment'])}. "
            f"Attributed revenue {ui.money(r['attributed_revenue'])}.",
            "UNDERPERFORMING"), unsafe_allow_html=True)

st.markdown("##### All campaigns")
if len(perf):
    show = perf.copy()
    show["brand"] = show["brand"].map(T.brand_name)
    show["audience_segment"] = show["audience_segment"].map(lambda x: SEG_NAMES.get(x, x))
    ui.styled_table(show.sort_values("attributed_revenue", ascending=False), height=320)

st.markdown(T.action(
    "Pause the underperformer, reallocate spend",
    "Redirect budget from the flagged campaign toward the highest-CVR audience above and "
    "pair it with the stock-aware offer set so the lift lands on in-stock, high-margin SKUs."),
    unsafe_allow_html=True)

ui.timing_footer()
