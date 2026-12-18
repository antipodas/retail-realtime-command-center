"""Performance proof, shows MEASURED benchmark results (never fabricated).

Two sources, deliberately kept apart so neither is mistaken for the other:
  - the STORED benchmark (benchmarks/*.json from scripts/benchmark.py), labelled
    with its date because it cannot change on reload; and
  - an on-demand LIVE measurement of the same weighted suite, rendered next to it
    with the delta, so a presenter can prove the stored numbers still hold.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import ui  # noqa: E402


def _find(name: str) -> Path:
    """Look for a benchmark file next to the app (deployed) then repo root (local)."""
    for base in (_APP_DIR, _ROOT):
        p = base / "benchmarks" / name
        if p.exists():
            return p
    return _APP_DIR / "benchmarks" / name


SUMMARY = _find("latest_summary.json")

ui.setup_page("Performance Proof")
ui.sidebar_brand()
ui.hero("Performance Proof",
        "Query latency measured on the Real-Time Lakehouse serving path: real numbers "
        "from a reproducible benchmark, kept apart from any promise.")

COMPARISON = _find("comparison_summary.json")

# --- Warehouse comparison (DBSQL → RT Small) ---------------------------------
comparison = None
if COMPARISON.exists():
    try:
        comparison = json.loads(COMPARISON.read_text())
    except Exception:
        comparison = None

if comparison and comparison.get("warehouses"):
    import plotly.graph_objects as go
    from lib import theme as T
    st.markdown("##### Warehouse comparison, DBSQL vs Real-Time Lakehouse")
    st.caption(f"Same governed gold tables, same query suite, "
               f"{len(comparison['warehouses'])} warehouses. "
               "Lower is faster. This is a real measurement, not a promise.")
    st.info(
        f"**Historical measurement from {ui.pretty_ts(comparison.get('timestamp_utc',''))}**, "
        "these numbers come from a stored benchmark run, so they **don't change when you "
        "reload the page**. To measure against the warehouses right now, use "
        "**⚡ Measure live now** below.", icon="📌")
    whs = comparison["warehouses"]
    names = [w["name"] for w in whs]
    p50 = [w["weighted_p50_ms"] for w in whs]
    p95 = [w["weighted_p95_ms"] for w in whs]
    cold = [w.get("cold_start_ms", 0) for w in whs]

    cols = st.columns(len(whs))
    for col, w in zip(cols, whs):
        with col:
            st.markdown(T.kpi(f"{w['name']}",
                              f"{w['weighted_p50_ms']:.0f} ms",
                              f"p95 {w['weighted_p95_ms']:.0f}ms · {w.get('engine','')}",
                              "flat"), unsafe_allow_html=True)

    fig = go.Figure()
    fig.add_trace(go.Bar(name="weighted p50", x=names, y=p50,
                         marker_color=T.SERIES[0], hovertemplate="%{y:.0f} ms<extra>p50</extra>"))
    fig.add_trace(go.Bar(name="weighted p95", x=names, y=p95,
                         marker_color=T.SERIES[2], hovertemplate="%{y:.0f} ms<extra>p95</extra>"))
    fig.update_layout(barmode="group")
    T.plotly_layout(fig, height=340, legend=True)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("Warehouses run in config order.")

    # Cold start is warehouse-startup time, not query time. Shown apart so a
    # 31s RT cold start can't be read as contradicting its 166ms steady-state p50.
    with st.expander("What about cold start?", expanded=False):
        st.markdown(
            "**Cold start** is how long the warehouse takes to be ready when it's "
            "off, it's **not** query time, which is why it's shown apart from "
            "the numbers above:\n\n"
            + "\n".join(f"- **{n}** · {c/1000:.1f} s startup" for n, c in zip(names, cold))
            + "\n\nReal-Time Lakehouse warehouses auto-stop after 10 minutes of "
            "inactivity. **Warm them up before a live demo** to measure steady "
            "state and not the startup.")
    st.markdown("---")

summary = None
if SUMMARY.exists():
    try:
        summary = json.loads(SUMMARY.read_text())
    except Exception:
        summary = None

has_measured = summary and summary.get("weighted_p50_ms") is not None

if not has_measured:
    st.warning(
        "**No measured run yet.** These are the only numbers this demo presents as "
        "*measured*, and they don't exist until the benchmark is run. Launch it "
        "against the `demo` profile:\n\n"
        "```bash\npython scripts/benchmark.py --iters 20 --warmup 2\n```\n"
        "The result is written to `benchmarks/latest_summary.json` and shows up here.",
        icon="📏")
else:
    st.markdown("##### Serving warehouse detail (Real-Time Warehouse (Small))")
    ui.kpi_row([
        {"label": "weighted p50", "value": f"{summary['weighted_p50_ms']:.0f} ms",
         "delta": "as the app sees it", "direction": "flat"},
        {"label": "weighted p95", "value": f"{summary['weighted_p95_ms']:.0f} ms",
         "direction": "flat"},
        {"label": "Cold start", "value": f"{summary.get('cold_start_ms', 0)/1000:.1f} s",
         "delta": "not query time", "direction": "flat"},
        {"label": "Source", "value": (summary.get("connection_source") or "demo")[:16],
         "direction": "flat"},
    ])
    st.caption(f"Measured on {ui.pretty_ts(summary.get('timestamp_utc', ''))} · "
               f"{len(summary.get('queries', []))} representative queries.")

    q = summary.get("queries", [])
    if q:
        df = pd.DataFrame(q)
        st.markdown("##### Latency by query pattern")
        ui.bar_chart(df.sort_values("p95_ms"), "name", "p95_ms", height=360, horizontal=True)
        st.markdown("##### Full results")
        cols = ["name", "desc", "p50_ms", "p95_ms", "p99_ms", "mean_ms", "rows", "iters"]
        ui.styled_table(df[[c for c in cols if c in df.columns]], height=320)

st.markdown("---")
st.markdown("##### ⚡ Measure live now")
st.caption("Run the same suite of 13 queries against both warehouses right now and "
           "compare the result with the historical measurement above. No caching: "
           "each query is a real round trip. Takes a few seconds (the warehouses "
           "must be warm).")

_live_cols = st.columns([1, 1, 2])
_iters = _live_cols[0].select_slider("Repetitions per query", [1, 2, 3, 5], value=1,
                                     key="pp_live_iters",
                                     help="13 queries per warehouse per repetition. At 1 "
                                          "it takes ~15 s; at 3, over a minute. More "
                                          "repetitions = more stable numbers.")
_go = _live_cols[1].button("⚡ Measure now  →", type="primary", key="pp_live_go")

if _go:
    if not da.is_live():
        st.error("Offline view, connect to the real-time warehouse to measure live.")
    else:
        from config.loader import load as _load

        from lib.db import measure_suite_live
        whs_cfg = _load().get("warehouses", [])
        bar = st.progress(0.0, text="Preparing…")

        def _tick(done, total, label):
            bar.progress(done / total, text=f"Measuring · {label}  ({done}/{total})")

        try:
            st.session_state["pp_live_results"] = measure_suite_live(
                whs_cfg, iters=_iters, progress=_tick)
            st.session_state["pp_live_when"] = datetime.now(timezone.utc)
        except Exception as e:  # noqa: BLE001
            st.session_state["pp_live_results"] = None
            st.error(f"Live measurement failed: {e}")
        bar.empty()

# Results persist in session state so they survive the rerun and stay on screen
# next to the historical numbers for comparison.
_live = st.session_state.get("pp_live_results")
if _live:
    from lib import theme as T
    when = st.session_state.get("pp_live_when")
    ago = f" · {(datetime.now(timezone.utc) - when).seconds}s ago" if when else ""
    st.markdown(f"**Live result{ago}**, same queries, same weights as the "
                f"historical run, so they're directly comparable.")

    hist = {w["name"]: w for w in (comparison or {}).get("warehouses", [])}
    kcols = st.columns(len(_live))
    for col, w in zip(kcols, _live):
        with col:
            if not w["ok"]:
                st.markdown(T.alert("critical", w["name"],
                                    (w.get("error") or "")[:160], "ERROR"),
                            unsafe_allow_html=True)
                continue
            h = hist.get(w["name"], {}).get("weighted_p50_ms")
            if h:
                diff = w["weighted_p50_ms"] - h
                delta = (f"{diff:+.0f} ms vs historical ({h:.0f} ms)")
                direction = "down" if diff <= 0 else "up"
            else:
                delta, direction = "no historical to compare", "flat"
            st.markdown(T.kpi(w["name"], f"{w['weighted_p50_ms']:.0f} ms",
                              delta, direction), unsafe_allow_html=True)

    okw = [w for w in _live if w["ok"] and w["weighted_p50_ms"]]
    if len(okw) >= 2:
        fastest = min(okw, key=lambda w: w["weighted_p50_ms"])
        slowest = max(okw, key=lambda w: w["weighted_p50_ms"])
        if fastest is not slowest:
            factor = slowest["weighted_p50_ms"] / fastest["weighted_p50_ms"]
            st.success(f"🏆 **{fastest['name']}** is **{factor:.1f}× faster** than "
                       f"{slowest['name']} in this live measurement "
                       f"({fastest['weighted_p50_ms']:.0f} ms vs "
                       f"{slowest['weighted_p50_ms']:.0f} ms, weighted p50).")

    st.caption("If a live number comes out well above the historical one, it's usually "
               "because the warehouse was cold: measure again and compare at steady state.")

st.caption("Want to fire single queries or a concurrent burst and watch latency and "
           "throughput in real time? Use the **Load & Concurrency Lab** page: it runs "
           "live queries (single or in parallel), shows the exact SQL with its round-trip "
           "time, and keeps a DBSQL vs RT log.")

st.markdown("---")
with st.expander("Methodology", expanded=False):
    st.markdown(
        "- Latency is wall-clock time around query execution and result collection: "
        "exactly what the app experiences.\n"
        "- Each query is warmed up N times (discarded) and then measured M times.\n"
        "- p50/p95/p99 are percentiles over the measured samples; the headline number "
        "is a **weighted** mix by how often the app fires each pattern.\n"
        "- Concurrency mode fires the light query mix from many threads for a fixed "
        "duration and reports throughput (queries/s) and tail latency.\n"
        "- This page's **live measurement** uses the same suite and the same weights as "
        "the offline benchmark, with fewer repetitions (it's a live check, not a "
        "replacement for `scripts/benchmark.py`).\n"
        "- **We never make numbers up.** If the warehouse doesn't respond, the benchmark "
        "errors out and writes nothing. See `docs/BENCHMARKING.md`.")

ui.timing_footer()
