"""Load & Concurrency Lab, run a single query or a burst of concurrent queries
against the selected warehouse and see live latency, throughput, and the exact
SQL that ran. This is the interactive counterpart to the (offline) benchmark
harness, so the audience can feel DBSQL vs Real-Time Warehouse (Small) under load, live.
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
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import queries as Q  # noqa: E402
from lib import theme as T  # noqa: E402
from lib import ui  # noqa: E402
from lib.db import active_warehouse_name, run_concurrent, schema_prefix, time_query  # noqa: E402

ui.setup_page("Load Lab")
ui.sidebar_brand()
ui.hero("Load & Concurrency Lab",
        "Fire one query or a burst of concurrent queries at the selected warehouse "
        "and watch latency, throughput and the exact SQL, live, no caching.")

if not da.is_live():
    st.warning("Offline preview, connect to the real-time warehouse to run the lab.", icon="🔌")
    ui.timing_footer()
    st.stop()

prefix = schema_prefix()
wh_name = active_warehouse_name()
st.markdown(f"<span class='rt-chip' style='color:{T.INK}'>Target · {wh_name}</span> "
            f"<span class='rt-subtle'>Change the warehouse in the sidebar to compare.</span>",
            unsafe_allow_html=True)

# The library of representative read queries used for both single + burst runs.
_LIB = {
    "Executive KPI headline": Q.EXEC_KPI_HEADLINE.format(c=prefix, days=7),
    "Hourly revenue trend": Q.EXEC_REVENUE_TREND.format(c=prefix, days=14),
    "Revenue by region": Q.EXEC_REGION_MIX.format(c=prefix, days=7),
    "Conversion trend": Q.EXEC_CONVERSION_TREND.format(c=prefix, days=14),
    "Real-time pulse movers": Q.PULSE_MOVERS.format(c=prefix),
    "Low-stock high-demand": Q.INV_LOW_STOCK_HIGH_DEMAND.format(c=prefix, region_filter=""),
    "Stock lookup by attributes": Q.INV_STOCK_LOOKUP.format(
        c=prefix, brand_filter="", category_filter="", region_filter=""),
    "Fulfillment pressure": Q.FULFILLMENT_REGION.format(c=prefix),
    "Heavy scan · sales aggregate (60d)": (
        f"SELECT region, brand, COUNT(*) lines, SUM(revenue) rev, SUM(units) units, "
        f"AVG(realized_margin_pct) margin FROM {prefix}.g_sales_enriched "
        f"GROUP BY region, brand ORDER BY rev DESC"),
}

tab_single, tab_burst, tab_race = st.tabs(
    ["▶ Single query", "⚡ Concurrency burst", "🏁 Engine race"])

# ---------------------------------------------------------------------------
# SINGLE QUERY
# ---------------------------------------------------------------------------
with tab_single:
    st.markdown("##### Run one query")
    q_name = st.selectbox("Query", list(_LIB.keys()), key="lab_single_q")
    sql = _LIB[q_name]
    with st.expander("SQL", expanded=False):
        st.code(sql, language="sql")
    if st.button("Run once  →", type="primary", key="lab_run_single"):
        with st.spinner(f"Running on {wh_name}…"):
            res = time_query(sql, warehouse_id=da.active_warehouse_id())
        from lib import runlog
        runlog.log_interaction(page="Load Lab · single", action="single_query",
                               warehouse_id=da.active_warehouse_id(), queries_run=1,
                               total_ms=res.get("ms"), errors=0 if res["ok"] else 1,
                               query_sample=sql)
        if res["ok"]:
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown(T.kpi("Round trip", f"{res['ms']:.0f} ms", wh_name, "flat"),
                            unsafe_allow_html=True)
            with c2:
                st.markdown(T.kpi("Rows", f"{res['rows']:,}", "returned", "flat"),
                            unsafe_allow_html=True)
            with c3:
                st.markdown(T.kpi("Warehouse", wh_name, "live · no cache", "flat"),
                            unsafe_allow_html=True)
        else:
            st.error(f"Query failed: {res['error']}")

# ---------------------------------------------------------------------------
# CONCURRENCY BURST
# ---------------------------------------------------------------------------
with tab_burst:
    st.markdown("##### Fire a burst of concurrent queries")
    st.caption("Simulates many users hitting the command center at once. Real-Time Lakehouse "
               "holds latency flatter as concurrency rises, that's the serving story. "
               "Numbers are real round-trips, no caching.")
    c1, c2, c3 = st.columns(3)
    total = c1.select_slider("Total queries", [10, 25, 50, 100, 200], value=50,
                             key="lab_total")
    concurrency = c2.select_slider("Concurrency (parallel)", [1, 4, 8, 16, 32], value=8,
                                   key="lab_conc")
    mix_light = c3.checkbox("Light mix (selective reads)", value=True, key="lab_light",
                            help="On = fast selective queries (high-concurrency pattern). "
                                 "Off = include heavy aggregate scans.")

    if st.button("Launch burst  →", type="primary", key="lab_run_burst"):
        light = ["Executive KPI headline", "Revenue by region", "Real-time pulse movers",
                 "Stock lookup by attributes", "Fulfillment pressure"]
        heavy = light + ["Heavy scan · sales aggregate (60d)", "Hourly revenue trend"]
        pool_names = light if mix_light else heavy
        # Build the submission list by cycling the chosen mix up to `total`.
        sql_list = [_LIB[pool_names[i % len(pool_names)]] for i in range(total)]
        with st.spinner(f"Firing {total} queries · {concurrency}-way parallel on {wh_name}…"):
            r = run_concurrent(sql_list, concurrency, warehouse_id=da.active_warehouse_id())

        from lib import runlog
        runlog.log_interaction(
            page="Load Lab · burst", action="concurrency_burst",
            warehouse_id=da.active_warehouse_id(), queries_run=r["submitted"],
            concurrency=concurrency, total_ms=(r["wall_s"] * 1000.0),
            p50_ms=r["p50_ms"], p95_ms=r["p95_ms"],
            throughput_qps=r["throughput_qps"], errors=r["errors"],
            query_sample=sql_list[0] if sql_list else "")

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(T.kpi("Throughput", f"{r['throughput_qps']} q/s",
                              f"{wh_name}", "up"), unsafe_allow_html=True)
        with k2:
            st.markdown(T.kpi("p95 latency", f"{r['p95_ms']:.0f} ms",
                              f"p50 {r['p50_ms']:.0f} · p99 {r['p99_ms']:.0f}", "flat"),
                        unsafe_allow_html=True)
        with k3:
            st.markdown(T.kpi("Wall time", f"{r['wall_s']:.1f} s",
                              f"{r['succeeded']}/{r['submitted']} ok", "flat"),
                        unsafe_allow_html=True)
        with k4:
            st.markdown(T.kpi("Errors", str(r["errors"]),
                              "under load", "down" if r["errors"] else "flat"),
                        unsafe_allow_html=True)

        # Latency distribution, manual bins so we can apply the graphite gradient
        # (tallest bin darkest), consistent with the other bar charts.
        if r["latencies_ms"]:
            import numpy as np
            st.markdown("##### Latency distribution (per query)")
            vals = np.asarray(r["latencies_ms"], dtype=float)
            counts, edges = np.histogram(vals, bins=min(30, max(5, len(vals) // 2 or 5)))
            centers = (edges[:-1] + edges[1:]) / 2
            fig = go.Figure(go.Bar(
                x=[round(c, 0) for c in centers], y=counts.tolist(),
                marker=dict(color=ui._gradient_colors(counts.tolist()), line=dict(width=0)),
                hovertemplate="%{y} queries · ~%{x:.0f} ms<extra></extra>"))
            fig.update_layout(xaxis_title="ms", yaxis_title="queries", bargap=0.05)
            T.plotly_layout(fig, height=300, legend=False)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        # Keep a comparison ledger across runs so the audience sees DBSQL vs RT.
        ledger = st.session_state.setdefault("lab_ledger", [])
        ledger.append({"warehouse": wh_name, "concurrency": concurrency,
                       "queries": r["submitted"], "qps": r["throughput_qps"],
                       "p50_ms": r["p50_ms"], "p95_ms": r["p95_ms"],
                       "p99_ms": r["p99_ms"], "errors": r["errors"]})
        st.markdown("##### Comparison ledger, switch warehouse in the sidebar and re-run")
        st.dataframe(pd.DataFrame(ledger[-12:]), use_container_width=True, hide_index=True)
        if st.button("Clear ledger", key="lab_clear_ledger"):
            st.session_state["lab_ledger"] = []

# ---------------------------------------------------------------------------
# ENGINE RACE, same query, all engines at once, fastest wins
# ---------------------------------------------------------------------------
with tab_race:
    from config.loader import load as _load

    from lib.db import race_engines
    st.markdown("##### Same query, every engine at once, fastest wins")
    st.caption("Fires the identical query to Serverless (DBSQL) and Real-Time Warehouse (Small) in "
               "parallel and shows the round-trip on each. Warm the RT warehouse "
               "first so you compare steady-state, not cold start.")
    race_q = st.selectbox("Query", list(_LIB.keys()),
                          index=list(_LIB.keys()).index("Heavy scan · sales aggregate (60d)")
                          if "Heavy scan · sales aggregate (60d)" in _LIB else 0,
                          key="lab_race_q")
    if st.button("🏁 Race the engines  →", type="primary", key="lab_run_race"):
        whs = _load().get("warehouses", [])
        with st.spinner("Racing all engines in parallel…"):
            results = race_engines(_LIB[race_q], whs)
        if results:
            winner = next((r for r in results if r["ok"]), None)
            slowest = max((r["ms"] for r in results if r["ok"]), default=None)
            for i, r in enumerate(results):
                # Real-Time Lakehouse in red, Serverless/DBSQL in black.
                col = "#c0392b" if "real-time" in r["name"].lower() else T.INK
                if not r["ok"]:
                    st.markdown(T.alert("critical", f"{r['name']}, failed",
                                        r["error"] or "", "ERROR"), unsafe_allow_html=True)
                    continue
                pct = (r["ms"] / slowest) if slowest else 1.0
                medal = "🥇" if i == 0 else ("🥈" if i == 1 else "🥉")
                speedup = (f" · {slowest / r['ms']:.1f}× faster than slowest"
                           if slowest and r["ms"] and r is winner and len(results) > 1 else "")
                st.markdown(
                    f"<div style='margin:8px 0'>"
                    f"<div style='display:flex;justify-content:space-between;font-weight:700;"
                    f"color:{T.INK};font-size:0.9rem'>"
                    f"<span>{medal} {r['name']} <span style='color:{T.TEXT_MUTED};"
                    f"font-weight:500'>· {r['engine']}</span></span>"
                    f"<span>{r['ms']:.0f} ms{speedup}</span></div>"
                    f"<div style='background:{T.GREY_LINE};height:16px;margin-top:4px'>"
                    f"<div style='background:{col};height:16px;width:{max(4, pct*100):.0f}%'></div>"
                    f"</div></div>", unsafe_allow_html=True)
            if winner:
                st.success(f"🏆 Fastest: **{winner['name']}** at {winner['ms']:.0f} ms.")
            # Log the race (one row per engine result path via burst-style entry).
            from lib import runlog
            for r in results:
                if r["ok"]:
                    runlog.log_interaction(page="Load Lab · race", action="single_query",
                                           warehouse_id=next((w["id"] for w in whs
                                                              if w["name"] == r["name"]), None),
                                           queries_run=1, total_ms=r["ms"], query_sample=_LIB[race_q])

st.markdown("---")
st.caption("Tip: run the same burst on Serverless Starter (DBSQL), then Real-Time Warehouse (Small) "
           ", the ledger keeps every run so you can compare QPS and tail latency side "
           "by side. Warm the RT warehouse first to exclude cold start.")

ui.timing_footer()
