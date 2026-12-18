"""Real-Time Retail Pulse, 'what changed in the last 15 minutes'."""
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

ui.setup_page("Real-Time Pulse")
ui.sidebar_brand()
ui.hero("Real-Time Retail Pulse",
        "The last-15-minute lens on the estate, surging demand, emerging anomalies "
        "and where to act first.")

movers = da.pulse_movers()
anomalies = da.pulse_anomalies()

# Headline pulse metrics
if len(movers):
    rev15 = movers["rev_15m"].sum()
    units15 = movers["units_15m"].sum()
    surging = int((movers["rev_change_pct"].fillna(0) > 0.5).sum())
    ui.kpi_row([
        {"label": "Revenue · last 15m", "value": ui.money(rev15), "delta": "rolling", "direction": "up"},
        {"label": "Units · last 15m", "value": ui.num(units15), "direction": "flat"},
        {"label": "Surging cells", "value": str(surging), "delta": ">+50%", "direction": "up"},
        {"label": "Active regions", "value": str(movers["region"].nunique()), "direction": "flat"},
    ])

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

c1, c2 = st.columns([2, 3])
with c1:
    st.markdown("##### 🚨 Anomaly cards · urgency-ranked")
    if len(anomalies):
        ranked = anomalies.sort_values("rev_15m", ascending=False).head(6)
        for _, r in ranked.iterrows():
            chg = r.get("rev_change_pct")
            sev = "critical" if (chg is None or chg != chg or chg > 1.0) else \
                  "serious" if chg > 0.5 else "warning"
            chg_txt = "new / no prior baseline" if (chg is None or chg != chg) else f"+{100*chg:.0f}% vs prior 15m"
            st.markdown(T.alert(
                sev, f"{T.brand_name(r['brand'])} · {r['category']}, {r['region']}",
                f"{ui.money(r['rev_15m'])} in the last 15 min · {chg_txt} · "
                f"+{int(r.get('units_delta', 0))} units.",
                "SPIKE"), unsafe_allow_html=True)
    else:
        st.info("No anomalies in the current window.")
with c2:
    st.markdown("##### Top movers · last 15 minutes")
    if len(movers):
        top = movers.sort_values("rev_15m", ascending=False).head(12).copy()
        top["Brand"] = top["brand"].map(T.brand_name)
        ui.bar_chart(top.assign(label=top["Brand"] + " · " + top["category"]),
                     "label", "rev_15m", height=420, horizontal=True)

st.markdown("##### Full pulse feed")
if len(movers):
    show = movers.copy()
    show["brand"] = show["brand"].map(T.brand_name)
    show = show.rename(columns={"rev_15m": "revenue_15m", "rev_change_pct": "change_vs_prior"})
    ui.styled_table(show.sort_values("revenue_15m", ascending=False), height=320)

st.markdown(T.action(
    "Act on the top anomaly now",
    "The command center flags the surge before a human would notice it. Route stock, "
    "adjust the recommendation feed and brief the regional merchandiser in one motion."),
    unsafe_allow_html=True)

ui.timing_footer()
