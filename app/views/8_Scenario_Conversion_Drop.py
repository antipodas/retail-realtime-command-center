"""Signature one-click scenario:
'Why are conversions dropping for Aurora-like products in Northern Europe?'
Stitches funnel + stock + campaign + fulfillment into a single diagnosis.
"""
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

ui.setup_page("Scenario")
ui.sidebar_brand()
ui.hero("Scenario: Conversion Diagnosis",
        "One click stitches four governed tables into a root-cause story, the moment "
        "fragmented signals become a single answer.")

c1, c2, c3 = st.columns([2, 2, 1])
brand = c1.selectbox("Brand", list(T.BRANDS.keys()),
                     format_func=T.brand_name)
region = c2.selectbox("Region", ["Northern Europe", "Iberia", "Southern Europe",
                                 "Americas", "APAC"])
run = c3.button("Diagnose  →", type="primary", use_container_width=True)

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

if run or True:  # always render with defaults so the panel is never blank
    res = da.scenario_conversion_drop(region, brand)
    r = res.iloc[0] if len(res) else None
    if r is not None:
        today = r.get("conv_today") or 0
        avg = r.get("conv_avg") or 0
        delta = (today - avg) / avg if avg else 0
        stockouts = int(r.get("stockout_skus") or 0)
        under = int(r.get("underperforming_campaigns") or 0)
        ship = r.get("fulfillment_pressure") or 0

        ui.kpi_row([
            {"label": "Conversion today", "value": ui.pct(today),
             "delta": f"{100*delta:+.0f}% vs avg",
             "direction": "down" if delta < -0.05 else "flat"},
            {"label": "Stock-out SKUs", "value": str(stockouts),
             "delta": "high-demand", "direction": "down" if stockouts else "flat"},
            {"label": "Underperforming campaigns", "value": str(under),
             "direction": "down" if under else "flat"},
            {"label": "Fulfillment pressure", "value": f"{ship:.2f}",
             "direction": "down" if ship > 0.55 else "flat"},
        ])

        st.markdown("### 🔍 Root-cause narrative")
        # alert() renders raw HTML, so use <b> (not markdown **) for emphasis.
        drivers = []
        if delta < -0.05:
            drivers.append(f"Conversion for <b>{T.brand_name(brand)}</b> in <b>{region}</b> is "
                           f"<b>{abs(100*delta):.0f}% below</b> its recent average.")
        if stockouts > 0:
            drivers.append(f"<b>{stockouts} high-demand SKUs are at stock-out risk</b> in "
                           f"{region}, shoppers arrive but can't buy their size/color.")
        if under > 0:
            drivers.append(f"<b>{under} campaign(s) targeting this brand are underperforming</b>, "
                           f"pulling low-intent traffic that doesn't convert.")
        if ship > 0.5:
            drivers.append(f"<b>Fulfillment pressure is elevated</b> (index {ship:.2f}), so "
                           f"longer delivery promises are suppressing checkout.")
        if not drivers:
            drivers.append("No single dominant driver, conversion is within normal range "
                           "for this brand/region.")

        sev = "critical" if (stockouts and delta < -0.05) else "serious" if drivers else "good"
        st.markdown(T.alert(sev, "Diagnosis",
                            " ".join(drivers), "ROOT CAUSE"), unsafe_allow_html=True)

        st.markdown(T.action(
            "Fix stock first, then re-activate",
            f"Replenish the {stockouts} at-risk SKUs in {region} (transfer from overstocked "
            f"nodes), pause the underperforming campaign, and only then re-target the segment "
            f"with the stock-aware offer set. Expect conversion to recover toward "
            f"{ui.pct(avg)}."),
            unsafe_allow_html=True)

        st.markdown("##### Supporting evidence")
        e1, e2 = st.columns(2)
        with e1:
            st.caption("High-demand stock-out risk (this region)")
            ls = da.low_stock_high_demand(region)
            if len(ls):
                l = ls.copy(); l["brand"] = l["brand"].map(T.brand_name)
                ui.styled_table(l.head(8), height=260)
        with e2:
            st.caption("Fulfillment pressure by region")
            ui.styled_table(da.fulfillment_region(), height=260)

ui.timing_footer()
