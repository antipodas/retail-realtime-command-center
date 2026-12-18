"""Product & inventory intelligence, best sellers, low-stock, margin at risk."""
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

ui.setup_page("Product & Inventory")
ui.sidebar_brand()
ui.hero("Product & Inventory Intelligence",
        "Best sellers, low-stock high-demand risk, margin at risk and markdown "
        "candidates, the merchandiser's cockpit.")

REGIONS = ["All", "Iberia", "Northern Europe", "Southern Europe", "Americas", "APAC"]
region = st.selectbox("Region", REGIONS)
region_arg = None if region == "All" else region

tabs = st.tabs(["🔥 Best sellers", "⚠️ Low-stock · high-demand",
                "📉 Margin at risk", "🏷️ Markdown candidates"])

with tabs[0]:
    st.markdown("##### Best sellers · trailing 7 days")
    bs = da.best_sellers(region=region_arg)
    if len(bs):
        b = bs.copy()
        b["brand"] = b["brand"].map(T.brand_name)
        c1, c2 = st.columns([3, 2])
        with c1:
            ui.bar_chart(b.head(10).assign(lbl=b["sku_id"]), "lbl", "units_7d",
                         height=360, horizontal=True)
        with c2:
            ui.styled_table(b[["sku_id", "brand", "category", "revenue_7d", "units_7d"]],
                            height=360)

with tabs[1]:
    st.markdown("##### Low-stock, high-demand, replenish now")
    ls = da.low_stock_high_demand(region=region_arg)
    if len(ls):
        st.error(f"{len(ls)} SKUs at stock-out risk with active demand.", icon="⚠️")
        l = ls.copy()
        l["brand"] = l["brand"].map(T.brand_name)
        ui.styled_table(l, height=360)
    else:
        st.success("No low-stock high-demand items in this region.")

with tabs[2]:
    st.markdown("##### Margin at risk, high-margin, aging inventory")
    mr = da.margin_at_risk(region=region_arg)
    if len(mr):
        m = mr.copy()
        m["brand"] = m["brand"].map(T.brand_name)
        ui.styled_table(m, height=360)
    else:
        st.success("No margin-at-risk concentrations here.")

with tabs[3]:
    st.markdown("##### Markdown candidates, aged, high days-of-cover")
    mc = da.markdown_candidates(region=region_arg)
    if len(mc):
        m2 = mc.copy()
        m2["brand"] = m2["brand"].map(T.brand_name)
        ui.styled_table(m2, height=360)

st.markdown(T.action(
    "Rebalance before you discount",
    "Several low-stock high-demand SKUs in one region overlap with overstock of the "
    "same style elsewhere. Transfer stock first; reserve markdowns for genuinely aged, "
    "high-cover inventory to protect gross margin."),
    unsafe_allow_html=True)

ui.timing_footer()
