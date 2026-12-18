"""AI Analyst / Copilot, natural-language questions over the retail data."""
from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import streamlit as st  # noqa: E402
from lib import copilot, ui  # noqa: E402
from lib import data_access as da  # noqa: E402
from lib import theme as T  # noqa: E402
from lib.db import schema_prefix  # noqa: E402

ui.setup_page("AI Analyst")
ui.sidebar_brand()
ui.hero("AI Retail Analyst",
        "Ask the estate anything in plain language. The copilot writes governed SQL "
        "against the gold serving tables and briefs you on the answer.")

st.markdown("##### Try a prebuilt question")
chips = st.columns(2)
if "copilot_q" not in st.session_state:
    st.session_state.copilot_q = ""
for i, q in enumerate(copilot.PREBUILT):
    if chips[i % 2].button(q, key=f"chip_{i}", use_container_width=True):
        st.session_state.copilot_q = q

q = st.text_input("Or type your own question",
                  value=st.session_state.copilot_q,
                  placeholder="e.g. Which brands are losing margin to markdowns in Iberia?")

go = st.button("Ask the analyst  →", type="primary")

if go and q.strip():
    prefix = schema_prefix()
    with st.spinner("Translating to SQL and querying the lakehouse…"):
        plan = copilot.nl_to_sql(q, prefix)
    engine = plan["engine"]
    badge = ("Foundation Model API" if engine.startswith("foundation")
             else "Curated query" if engine == "curated"
             else "Deterministic fallback (model offline)")
    st.markdown(f"<span class='rt-chip' style='background:{T.ACCENT}22;color:{T.ACCENT};'>"
                f"{badge}</span>", unsafe_allow_html=True)

    if plan.get("explanation"):
        st.markdown(f"<div class='rt-copilot-answer'>{plan['explanation']}</div>",
                    unsafe_allow_html=True)

    with st.expander("Generated SQL", expanded=False):
        st.code(plan["sql"], language="sql")

    try:
        df = da.run_adhoc(plan["sql"])
        if len(df):
            # Auto-chart: if there's a numeric measure + a category dim, draw a bar.
            num_cols = [c for c in df.columns if df[c].dtype.kind in "if"]
            cat_cols = [c for c in df.columns if df[c].dtype.kind not in "if"]
            c1, c2 = st.columns([3, 2]) if (num_cols and cat_cols) else (st.container(), None)
            with c1:
                ui.styled_table(df, height=360)
            if num_cols and cat_cols and c2 is not None:
                with c2:
                    st.markdown("###### Quick view")
                    ui.bar_chart(df.head(12), cat_cols[0], num_cols[0], height=340,
                                 horizontal=True)
            # Narrative summary
            with st.spinner("Summarizing…"):
                summary = copilot.summarize(q, list(df.columns),
                                            [tuple(r) for r in df.head(15).to_numpy()])
            st.markdown("###### Executive summary")
            st.markdown(f"<div class='rt-copilot-answer'>{summary}</div>",
                        unsafe_allow_html=True)
        else:
            st.info("Query ran but returned no rows.")
    except Exception as e:  # noqa: BLE001
        st.error(f"Query failed: {e}")
        if not da.is_live():
            st.caption("You're in offline preview, the copilot can plan SQL, but "
                       "executing it needs a live real-time warehouse connection.")

st.markdown("---")
st.caption("The copilot is SELECT-only and schema-grounded. NL→SQL runs on the "
           "Databricks Foundation Model API; a deterministic engine answers the "
           "prebuilt questions if the model is unreachable, so the demo never dead-ends.")

ui.timing_footer()
