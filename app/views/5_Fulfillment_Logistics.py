"""Fulfillment & logistics panel, node pressure, shipment risk."""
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

ui.setup_page("Fulfillment")
ui.sidebar_brand()
ui.hero("Fulfillment & Logistics",
        "Where the network is under pressure, backlog, labor and shipping risk, ranked "
        "so operations can intervene before SLAs slip.")

reg = da.fulfillment_region()

if len(reg):
    reg = reg.sort_values("pressure_index", ascending=False)
    worst = reg.iloc[0]
    ui.kpi_row([
        {"label": "Peak pressure region", "value": worst["region"],
         "delta": f"index {worst['pressure_index']:.2f}", "direction": "down"},
        {"label": "Total backlog", "value": ui.num(reg["total_backlog"].sum()),
         "delta": "pick/pack units", "direction": "flat"},
        {"label": "Avg on-time", "value": ui.pct(reg["avg_on_time_pct"].mean()),
         "direction": "flat"},
        {"label": "Nodes monitored", "value": ui.num(reg["nodes"].sum()), "direction": "flat"},
    ])

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

c1, c2 = st.columns([3, 2])
with c1:
    st.markdown("##### Composite pressure index by region")
    if len(reg):
        ui.bar_chart(reg, "region", "pressure_index", height=320)
with c2:
    st.markdown("##### Peak region gauge")
    if len(reg):
        ui.gauge(worst["pressure_index"], f"{worst['region']} pressure", height=300)

st.markdown("##### Network pressure map")
st.caption("Fulfillment pressure by region, bubble size = backlog, red intensity = "
           "delay risk. The disrupted region lights up.")
if len(reg):
    ui.region_map(reg, region_col="region", size_col="total_backlog",
                  color_col="avg_delay_risk", height=380)

st.markdown("##### Node-level detail")
region_filter = st.selectbox("Filter nodes by region",
                             ["All"] + reg["region"].tolist() if len(reg) else ["All"])
nodes = da.fulfillment_nodes(None if region_filter == "All" else region_filter)
if len(nodes):
    n = nodes.copy()
    for col in ("labor_pressure", "shipping_pressure", "delay_risk", "on_time_pct"):
        if col in n:
            n[col] = n[col].round(3)
    ui.styled_table(n.sort_values("delay_risk", ascending=False), height=320)

st.markdown(T.action(
    f"Flex capacity into {worst['region'] if len(reg) else 'the peak region'}",
    "The backlog and delay-risk spike is concentrated in one region. Shift ship-from-store "
    "allocation to nearby low-pressure nodes and pre-warn customers on at-risk orders to "
    "protect the SLA and NPS."),
    unsafe_allow_html=True)

ui.timing_footer()
