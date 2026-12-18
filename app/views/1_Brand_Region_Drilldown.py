"""Brand & region drill-down with live filters."""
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

ui.setup_page("Drill-down")
ui.sidebar_brand()
ui.hero("Brand & Region Drill-down",
        "Slice the estate by brand, region, channel and time, the same governed "
        "gold tables, filtered in milliseconds.")

REGIONS = ["All", "Iberia", "Northern Europe", "Southern Europe", "Americas", "APAC"]
BRANDS = ["All"] + list(T.BRANDS.keys())
CHANNELS = ["All", "store", "digital"]

f1, f2, f3, f4 = st.columns(4)
brand = f1.selectbox("Brand", BRANDS, format_func=lambda b: T.brand_name(b) if b != "All" else "All brands")
region = f2.selectbox("Region", REGIONS)
channel = f3.selectbox("Channel", CHANNELS, format_func=lambda c: c.title() if c != "All" else "All channels")
days = f4.select_slider("Window", [1, 3, 7, 14, 30], value=7, format_func=lambda d: f"Last {d}d")

df = da.drilldown(days, brand, region, channel)

if len(df):
    tot_rev = df["revenue"].sum()
    tot_units = df["units"].sum()
    avg_margin = (df["margin_pct"] * df["revenue"]).sum() / max(tot_rev, 1)
    avg_disc = df["avg_discount"].mean() if "avg_discount" in df else 0
    ui.kpi_row([
        {"label": "Revenue", "value": ui.money(tot_rev), "direction": "flat"},
        {"label": "Units", "value": ui.num(tot_units), "direction": "flat"},
        {"label": "Weighted margin", "value": ui.pct(avg_margin), "direction": "flat"},
        {"label": "Avg discount", "value": ui.pct(avg_disc), "direction": "flat"},
    ])
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### Revenue by brand")
        g = df.groupby("brand", as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
        g["brand_name"] = g["brand"].map(T.brand_name)
        ui.bar_chart(g, "brand_name", "revenue", color_by="brand", height=300)
    with c2:
        st.markdown("##### Revenue by region")
        g2 = df.groupby("region", as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
        ui.bar_chart(g2, "region", "revenue", height=300)

    st.markdown("##### Detail")
    show = df.copy()
    show["brand"] = show["brand"].map(T.brand_name)
    ui.styled_table(show.sort_values("revenue", ascending=False), height=340)
else:
    st.warning("No rows for this filter combination.")

ui.timing_footer()
