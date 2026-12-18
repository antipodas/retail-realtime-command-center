"""About this Demo, the presenter's explainer. Shows what the audience is
looking at: the synthetic dataset sizes (live row counts), the architecture,
the warehouses in play, and the scripted storyline moments.
"""
from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import theme as T  # noqa: E402
from lib import ui  # noqa: E402
from lib.db import schema_prefix  # noqa: E402

from config.loader import load  # noqa: E402

ui.setup_page("About")
ui.sidebar_brand()
ui.hero("About this Demo",
        "What you're looking at, a governed retail estate across the Nimbus Group group "
        "brands, served on Databricks + Real-Time Lakehouse. The data is 100% synthetic; "
        "only the brand labels are the group's.")

cfg = load()
prefix = schema_prefix()

# --- What this is -----------------------------------------------------------
st.markdown("##### The story")
st.markdown(
    "A global fast-fashion estate across the **Nimbus Group group brands**, Nimbus, "
    "Northline, Maison Duo, Bloc, Strada and Oasi, over five regions, "
    "sold through stores and e-commerce. The underlying data is **100% synthetic** "
    "(generated, not real Nimbus Group data); only the brand labels are the group's. "
    "The command center unifies sales, e-commerce behavior, inventory, campaigns "
    "and fulfillment into one governed, low-latency view, and surfaces "
    "near-real-time anomalies + recommended actions.")

# --- Live dataset sizes -----------------------------------------------------
st.markdown("##### Dataset, live row counts (Unity Catalog gold tables)")
st.caption(f"Catalog `{cfg['databricks']['catalog']}` · schema `{cfg['databricks']['schema']}`")

GOLD = [
    ("g_sales_enriched", "Line-level sales, enriched (stores + e-commerce)"),
    ("g_conversion_funnel", "Segment × region × brand funnel (views→adds→purchases)"),
    ("g_inventory_health", "Inventory position + demand signal per SKU/location"),
    ("g_exec_kpis_hourly", "Pre-aggregated executive KPIs by hour"),
    ("g_campaign_performance", "Campaign funnel vs type benchmark"),
    ("g_fulfillment_nodes", "Fulfillment node pressure signals"),
    ("g_realtime_pulse", "Materialized last-15-minute delta"),
]

if da.is_live():
    rows = []
    for t, desc in GOLD:
        try:
            df = da.run_adhoc(f"SELECT COUNT(*) AS n FROM {prefix}.{t}")
            n = int(df.iloc[0]["n"]) if len(df) else 0
        except Exception:
            n = None
        rows.append({"table": t, "rows": f"{n:,}" if n is not None else ", ", "what it holds": desc})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
else:
    st.info("Offline preview, connect to the real-time warehouse to show live row counts.", icon="🔌")

# --- Scale profile ----------------------------------------------------------
scale_name = cfg["default_scale"]
sp = cfg["scales"][scale_name]
c1, c2, c3, c4 = st.columns(4)
c1.markdown(T.kpi("Scale profile", scale_name, "configurable", "flat"), unsafe_allow_html=True)
c2.markdown(T.kpi("Catalog SKUs", f"{sp['skus']:,}", "products", "flat"), unsafe_allow_html=True)
c3.markdown(T.kpi("Stores", f"{sp['stores']:,}", "+ 7 digital channels", "flat"), unsafe_allow_html=True)
c4.markdown(T.kpi("History", f"{sp['days_history']} days", "of activity", "flat"), unsafe_allow_html=True)

st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

# --- Warehouses -------------------------------------------------------------
st.markdown("##### Warehouses in this demo")
st.caption("Prep runs on standard serverless DBSQL; serving runs on Real-Time Lakehouse. "
           "Use the sidebar selector to switch which warehouse serves the app.")
wh = pd.DataFrame([{"name": w["name"], "engine": w.get("engine"), "size": w.get("size"),
                    "role": w.get("role")} for w in cfg.get("warehouses", [])])
st.dataframe(wh, use_container_width=True, hide_index=True)

# --- Architecture -----------------------------------------------------------
st.markdown("##### Architecture (read path)")
st.markdown(T.architecture_diagram(), unsafe_allow_html=True)

# --- Storyline --------------------------------------------------------------
st.markdown("##### Scripted storyline moments")
st.caption("The generator injects these dramatic events anchored to *now*, so the "
           "demo always has something live to react to:")
STORY = [
    ("Demand spike", "Nimbus Outerwear surges in Northern Europe in the last 15 minutes."),
    ("Localized stock-out risk", "High-demand SKUs go to stock-out risk in Iberia at the same time."),
    ("Underperforming campaign", "A recent campaign converts far below its type benchmark."),
    ("Cannibalization", "A new Northline trend item eats into a Nimbus core best-seller."),
    ("Fulfillment disruption", "A region's fulfillment nodes spike in backlog + delay risk."),
    ("Margin erosion", "Deeper markdowns on Footwear & Bags erode gross margin."),
    ("Loyalty conversion drop", "Premium Loyalists' conversion dips despite steady traffic."),
]
for title, body in STORY:
    st.markdown(T.alert("info", title, body, "STORYLINE"), unsafe_allow_html=True)

st.markdown(T.action(
    "How to present this",
    "Open on the Executive Overview (DBSQL) and hit 🔴 Go Live so the KPIs move on "
    "their own (↩ Reset to start rewinds it). Walk the Real-Time Pulse and Scenario "
    "Diagnosis, ask the AI Analyst a question, then in the Load Lab run the 🏁 Engine "
    "race and a concurrency burst across DBSQL vs Real-Time Warehouse (Small). Finish on the "
    "Fulfillment map (disrupted region lit up) and Performance Proof / Engine History. "
    "See docs/DEMO_GUIDE.md for the 7-min and 20-min scripts."),
    unsafe_allow_html=True)

ui.timing_footer()
