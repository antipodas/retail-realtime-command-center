"""Engine Comparison History, reads the engine_run_log Delta table and shows how
each warehouse (DBSQL vs Real-Time Warehouse (Small)) performed across every interaction people
made during the demo: who ran it, when, latency, queries, throughput.
"""
from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from lib import data_access as da  # noqa: E402
from lib import runlog  # noqa: E402
from lib import theme as T  # noqa: E402
from lib import ui  # noqa: E402

ui.setup_page("Engine History")
ui.sidebar_brand()
ui.hero("Engine Comparison, History",
        "Every warehouse interaction people made in this demo, logged to a governed "
        "Delta table: who, when, which engine, latency and throughput. Compare how "
        "DBSQL and Real-Time Warehouse (Small) performed across real clicks.")

if not da.is_live():
    st.warning("Offline preview, connect to the real-time warehouse to read the run-log.", icon="🔌")
    ui.timing_footer()
    st.stop()

df = runlog.read_log(500)
if df.empty:
    st.info("No interactions logged yet. Browse a few pages and run the **Load & "
            "Concurrency Lab** on different warehouses, each interaction is recorded "
            "here (the app service principal writes; the row records the SSO user).",
            icon="🗒️")
    ui.timing_footer()
    st.stop()

# Coerce numerics
for c in ("total_ms", "p50_ms", "p95_ms", "throughput_qps", "queries_run",
          "concurrency", "errors", "sales_rows"):
    if c in df.columns:
        df[c] = df[c].astype(float)

# --- Headline: interactions + engines seen -----------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.markdown(T.kpi("Interactions logged", f"{len(df):,}", "all users", "flat"), unsafe_allow_html=True)
c2.markdown(T.kpi("Engines exercised", str(df["warehouse_name"].nunique()),
                  "warehouses", "flat"), unsafe_allow_html=True)
c3.markdown(T.kpi("Users", str(df["user_email"].nunique()), "distinct", "flat"),
            unsafe_allow_html=True)
c4.markdown(T.kpi("Bursts", str(int((df["action"] == "concurrency_burst").sum())),
                  "load tests", "flat"), unsafe_allow_html=True)

st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

# --- Per-engine averages -----------------------------------------------------
# Fixed, high-contrast colour per engine for maximum legibility:
#   Real-Time Lakehouse → red · DBSQL/Serverless → black.
def _engine_color(name: str) -> str:
    n = (name or "").lower()
    if "real-time" in n:
        return "#c0392b"          # red
    return T.INK                  # black (Serverless / DBSQL / other)


st.markdown("##### Average latency by engine, across all interactions")
by_engine = (df.groupby("warehouse_name")
             .agg(interactions=("warehouse_name", "size"),
                  avg_total_ms=("total_ms", "mean"),
                  avg_p95_ms=("p95_ms", "mean"),
                  avg_qps=("throughput_qps", "mean"))
             .reset_index()
             .sort_values("avg_total_ms"))
cc = st.columns(2)
with cc[0]:
    fig = go.Figure(go.Bar(x=by_engine["warehouse_name"], y=by_engine["avg_total_ms"],
                           marker_color=[_engine_color(w) for w in by_engine["warehouse_name"]],
                           hovertemplate="%{y:.0f} ms<extra></extra>"))
    fig.update_layout(yaxis_title="avg total ms")
    T.plotly_layout(fig, height=300, legend=False)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with cc[1]:
    bursts = df[df["action"] == "concurrency_burst"]
    if len(bursts):
        g = bursts.groupby("warehouse_name")["throughput_qps"].mean().reset_index()
        fig2 = go.Figure(go.Bar(x=g["warehouse_name"], y=g["throughput_qps"],
                                marker_color=[_engine_color(w) for w in g["warehouse_name"]],
                                hovertemplate="%{y:.1f} q/s<extra></extra>"))
        fig2.update_layout(yaxis_title="avg throughput (q/s) · bursts")
        T.plotly_layout(fig2, height=300, legend=False)
        st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})
    else:
        st.caption("Run a concurrency burst in the Load Lab to populate throughput.")

st.dataframe(by_engine.round(1), use_container_width=True, hide_index=True)

# --- Latency over time (the sequence of clicks) ------------------------------
st.markdown("##### Latency over the sequence of interactions")
st.caption("Each point is one interaction, Real-Time Warehouse (Small) in red, Serverless (DBSQL) "
           "in black. Watch RT stay low and flat as people switch engines back and "
           "forth.")
fig3 = go.Figure()
for wh in sorted(df["warehouse_name"].dropna().unique()):
    d = df[df["warehouse_name"] == wh].sort_values("run_ts")
    fig3.add_trace(go.Scatter(x=d["run_ts"], y=d["total_ms"], name=wh, mode="lines+markers",
                              line=dict(color=_engine_color(wh), width=2.5),
                              marker=dict(color=_engine_color(wh), size=7)))
fig3.update_layout(yaxis_title="total ms")
T.plotly_layout(fig3, height=320, legend=True)
st.plotly_chart(fig3, use_container_width=True, config={"displayModeBar": False})

# --- Full log ---------------------------------------------------------------
head_l, head_r = st.columns([3, 1])
with head_l:
    st.markdown("##### Full interaction log")
with head_r:
    if st.button("🗑 Clear log", key="rt_clear_runlog", use_container_width=True):
        ok, msg = runlog.clear_run_log()
        if not ok:
            st.session_state["_rt_clear_err"] = msg
        st.rerun()   # re-read the (now empty) log and repaint immediately

if st.session_state.pop("_rt_clear_err", None):
    st.error("Could not clear the log, check the app service principal has "
             "MODIFY on engine_run_log.")

show = df.copy()
show = show.rename(columns={"warehouse_name": "engine_wh"})
ui.styled_table(show[["run_ts", "user_email", "page", "action", "engine_wh",
                      "warehouse_engine", "queries_run", "concurrency", "total_ms",
                      "p95_ms", "throughput_qps", "errors", "sales_rows"]], height=360)

st.caption("Rows are written by the app service principal on the prep (DBSQL) warehouse "
           ", Real-Time Lakehouse is read-only, and each row records the SSO user who "
           "triggered it. Table: engine_run_log.")

ui.timing_footer()
