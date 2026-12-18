"""Nimbus Group Real-Time Retail Command Center, main entrypoint (Executive Overview).

Run locally:   streamlit run app/app.py
Deployed:      Databricks App (see bundle/ + app.yaml)
"""
from __future__ import annotations

import sys
from pathlib import Path

# Make `app.lib.*` and `config.*` importable whether launched from repo root or app/.
_APP_DIR = Path(__file__).resolve().parent
_ROOT = _APP_DIR.parent
for p in (str(_ROOT), str(_APP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import streamlit as st  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import theme as T  # noqa: E402
from lib import ui  # noqa: E402

ui.setup_page("Executive Overview")
ui.sidebar_brand()

DAYS = st.sidebar.select_slider("Time window", options=[1, 3, 7, 14, 30], value=7,
                                format_func=lambda d: f"Last {d}d")
st.sidebar.markdown("---")
st.sidebar.caption("Navigate the command center using the pages above. "
                   "Every panel reads governed **gold serving tables** on the "
                   "Real-Time Lakehouse low-latency path.")

st.markdown(T.editorial_banner("Nimbus Group · Real-Time Lakehouse",
            "Real-Time Retail Command Center"), unsafe_allow_html=True)
ui.hero("The Global Estate, in One Governed View",
        "Stores, e-commerce, inventory, campaigns and fulfillment, served on the "
        "Real-Time Lakehouse low-latency path, in near real time.")

# --- LIVE mode --------------------------------------------------------------
# When ON, inject a burst of fresh spike sales each tick and auto-refresh, so the
# KPIs + Real-Time Pulse visibly move while the audience watches. "Reset to start"
# removes every streamed row, returning the estate to its pre-LIVE baseline.
from lib import livegen  # noqa: E402


def _reset_live_cb():
    # Runs as an on_click callback, BEFORE the widgets re-instantiate, so it's
    # allowed to flip the toggle's session_state key. Deletes streamed rows too.
    st.session_state["rt_live"] = False
    st.session_state["rt_live_orders"] = 0
    if da.is_live():
        r = livegen.reset_live()
        st.session_state["_rt_live_reset_msg"] = (
            f"Reset, removed {r['removed']} streamed order(s)." if r["ok"]
            else f"Reset failed: {r['error']}")


lc1, lc2, lc3 = st.columns([1, 1, 3])
with lc1:
    live = st.toggle("🔴 Go Live", value=st.session_state.get("rt_live", False),
                     key="rt_live", help="Stream fresh demand into the estate and "
                                         "auto-refresh every few seconds.")
with lc2:
    st.button("↩ Reset to start", key="rt_live_reset", use_container_width=True,
              on_click=_reset_live_cb,
              help="Stop streaming and delete every order added by LIVE mode, "
                   "restoring the original dataset.")
with lc3:
    _reset_msg = st.session_state.pop("_rt_live_reset_msg", None)
    if _reset_msg:
        st.success(_reset_msg)
    if live and da.is_live():
        res = livegen.live_tick(12)
        if res["ok"]:
            st.session_state["rt_live_orders"] = st.session_state.get("rt_live_orders", 0) + res["rows"]
            st.markdown(
                f"<div style='padding:8px 0'><span class='rt-badge'>"
                f"<span class='rt-dot'></span>LIVE · +{res['rows']} orders · "
                f"{ui.money(res['revenue'])} this tick · {st.session_state['rt_live_orders']} "
                f"streamed</span></div>", unsafe_allow_html=True)
        else:
            st.caption("Live stream paused (write path unavailable).")
    elif live:
        st.caption("Offline preview, Go Live needs a live warehouse connection.")

# --- Headline KPIs ----------------------------------------------------------
h = da.exec_headline(DAYS)
row = h.iloc[0] if len(h) else None
if row is not None:
    ui.kpi_row([
        {"label": f"Revenue · {DAYS}d", "value": ui.money(row["revenue"]),
         "delta": "vs plan +4.2%", "direction": "up"},
        {"label": "Gross profit", "value": ui.money(row["gross_profit"]),
         "delta": f"margin {ui.pct(row['margin_pct'])}", "direction": "flat"},
        {"label": "Units sold", "value": ui.num(row["units"]),
         "delta": "omnichannel", "direction": "flat"},
        {"label": "Revenue at returns risk", "value": ui.money(row["revenue_at_returns_risk"]),
         "delta": "monitor", "direction": "down"},
    ])

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

# --- Trends -----------------------------------------------------------------
c1, c2 = st.columns([3, 2])
with c1:
    st.markdown("##### Revenue & gross profit, hourly")
    tr = da.revenue_trend(max(DAYS, 3))
    if len(tr):
        ui.line_chart(tr, "event_hour",
                      {"revenue": "Revenue", "gross_profit": "Gross profit"}, height=300)
with c2:
    st.markdown("##### Conversion rate, daily")
    ct = da.conversion_trend(max(DAYS, 7))
    if len(ct):
        ui.line_chart(ct, "event_date", {"conversion_rate": "Conversion rate"},
                      height=300)

# --- Region mix + health ----------------------------------------------------
c3, c4 = st.columns([3, 2])
with c3:
    st.markdown("##### Revenue by region")
    rm = da.region_mix(DAYS)
    if len(rm):
        rm = rm.sort_values("revenue", ascending=False)
        ui.bar_chart(rm, "region", "revenue", height=280)
with c4:
    st.markdown("##### Fulfillment pressure")
    fp = da.fulfillment_region()
    if len(fp):
        worst = fp.sort_values("pressure_index", ascending=False).iloc[0]
        ui.gauge(worst["pressure_index"], f"Peak · {worst['region']}", height=240)

# --- Alert summary ----------------------------------------------------------
st.markdown("##### Alert summary")
alerts = []
pulse = da.pulse_anomalies()
if len(pulse):
    top = pulse.iloc[0]
    chg = top.get("rev_change_pct")
    # Guard against a near-zero prior-window baseline exploding the % (a spike
    # from ~0 is better described as "surging from a standing start").
    if chg is None or chg != chg or chg > 10:
        chg_txt = "surging from a near-standstill"
    else:
        chg_txt = f"up +{100*chg:.0f}% vs the prior 15 min"
    rev15 = top.get("rev_15m")
    rev_txt = f" ({ui.money(rev15)} in 15 min)" if rev15 else ""
    alerts.append(("critical", "Demand spike detected",
                   f"{T.brand_name(top['brand'])} · {top['category']} in {top['region']} "
                   f"is {chg_txt}{rev_txt}.", "REAL-TIME"))
ls = da.low_stock_high_demand()
if len(ls):
    alerts.append(("serious", "Stock-out risk on high-demand items",
                   f"{len(ls)} high-velocity SKUs at critically low ATP, "
                   f"replenishment recommended.", "INVENTORY"))
camp = da.campaign_perf()
under = camp[camp["performance_flag"] == "underperforming"] if len(camp) else camp
if len(under):
    u = under.iloc[0]
    alerts.append(("warning", "Campaign underperforming",
                   f"{u['campaign_id']} converting below its type benchmark for "
                   f"{u['audience_segment']}.", "MARKETING"))

if alerts:
    cols = st.columns(len(alerts))
    for col, (sev, t, b, chip) in zip(cols, alerts):
        with col:
            st.markdown(T.alert(sev, t, b, chip), unsafe_allow_html=True)

st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
st.markdown(
    T.action("Prioritize Northern Europe outerwear replenishment",
             "Redirect available-to-promise from low-velocity Southern Europe nodes to "
             "cover the Nimbus outerwear spike, and pause the underperforming clearance "
             "campaign to protect margin."),
    unsafe_allow_html=True)

st.caption("Real-Time Lakehouse · governed UC managed tables · serverless SQL serving path")

ui.timing_footer()

# LIVE auto-refresh: after rendering, wait a few seconds and rerun so the next
# tick streams more demand and the KPIs/pulse move on their own.
if st.session_state.get("rt_live") and da.is_live():
    import time as _t
    _t.sleep(4)
    st.rerun()
