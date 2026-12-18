"""AI Analyst / Copilot for the Retail Command Center.

Two capabilities:
  1. NL -> SQL over the gold serving tables (schema-grounded).
  2. Narrative summarization of a result set for an executive audience.

Backed by the Databricks Foundation Model API (no external paid service). If the
model endpoint is unreachable, a deterministic rules engine handles a curated set
of prebuilt questions so the demo NEVER dead-ends live.
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache

from config.loader import load

# Compact schema description grounding the model. Only gold serving tables.
GOLD_SCHEMA_DOC = """
Tables (all in the configured catalog.schema; refer to them by bare name, the app
prefixes them):

g_exec_kpis_hourly(event_hour ts, event_date date, region, brand, channel_type,
  revenue, gross_profit, units, avg_discount, avg_margin, revenue_at_returns_risk,
  order_lines)
g_sales_enriched(event_ts, event_date, event_hour, sku_id, brand, category,
  subcategory, season, margin_band, lifecycle_status, location_id, channel_type,
  region, country, city, format, cluster, units, unit_list_price, discount_pct,
  revenue, gross_profit, returns_risk, promotion_flag, realized_margin_pct)
g_conversion_funnel(event_date, event_hour, segment_id, region, channel_id,
  brand_affinity, views, adds, purchases, abandoned, sessions, conversion_rate,
  add_to_cart_rate)
g_inventory_health(snapshot_ts, sku_id, brand, category, subcategory, margin_band,
  gross_margin_pct, lifecycle_status, list_price, location_id, region, on_hand,
  reserved, available_to_promise, inbound, stock_age_days, stock_risk_flag,
  units_7d, revenue_7d, days_of_cover, margin_at_risk_flag)
g_fulfillment_pressure(region, nodes, avg_delay_risk, max_delay_risk, total_backlog,
  avg_labor_pressure, avg_shipping_pressure, avg_on_time_pct, pressure_index)
g_campaign_performance(campaign_id, campaign_type, audience_segment, channel_id,
  brand, exposures, clicks, conversions, ctr, cvr, cvr_vs_type_pct,
  performance_flag, attributed_revenue)
g_realtime_pulse(region, brand, category, rev_15m, units_15m, lines_15m, rev_prev,
  rev_change_pct, units_delta)

Rules: SELECT-only. Always LIMIT to <= 200 rows. Use current_date()/current_timestamp()
for recency. brand/brand_affinity are stored as CODES; map Nimbus Group brand names to
codes: Nimbus=AURORA, Maison Duo=MAISON, Northline=PULSE, Bloc=TERRA,
Strada=LUME, Oasi=ORIGIN. Always filter by the CODE.
regions: Iberia, Northern Europe, Southern Europe, Americas, APAC.
"""

# Prebuilt prompts surfaced as one-click chips in the UI.
PREBUILT = [
    "Why are conversions dropping for Nimbus in Northern Europe?",
    "Which regions have the highest fulfillment pressure right now?",
    "Show me low-stock high-demand items in Iberia",
    "Top 10 SKUs by revenue in the last 7 days",
    "Which campaigns are underperforming and for which audience?",
    "Where is margin most at risk from markdowns?",
    "What changed in the last 15 minutes?",
]

# Deterministic fallback: prebuilt question -> (sql template using {c}, explanation)
_FALLBACK = {
    "why are conversions dropping for nimbus in northern europe?": (
        """SELECT event_date, ROUND(SUM(purchases)/NULLIF(SUM(views),0),4) AS conversion_rate,
                  SUM(views) AS views, SUM(purchases) AS purchases
           FROM {c}.g_conversion_funnel
           WHERE region='Northern Europe' AND brand_affinity='AURORA'
           GROUP BY event_date ORDER BY event_date DESC LIMIT 30""",
        "Conversion trend for Nimbus in Northern Europe. Cross-reference with the "
        "stock-out risk and fulfillment panels, the driver is usually stock, "
        "not demand."),
    "which regions have the highest fulfillment pressure right now?": (
        """SELECT region, ROUND(pressure_index,3) AS pressure_index,
                  ROUND(avg_delay_risk,3) AS avg_delay_risk, total_backlog,
                  ROUND(avg_on_time_pct,3) AS on_time_pct
           FROM {c}.g_fulfillment_pressure ORDER BY pressure_index DESC LIMIT 10""",
        "Regions ranked by composite fulfillment pressure index."),
    "show me low-stock high-demand items in iberia": (
        """SELECT sku_id, brand, category, available_to_promise, units_7d,
                  ROUND(days_of_cover,1) AS days_of_cover, ROUND(gross_margin_pct,3) AS margin
           FROM {c}.g_inventory_health
           WHERE region='Iberia' AND stock_risk_flag='stockout_risk' AND units_7d>0
           ORDER BY units_7d DESC LIMIT 30""",
        "High-velocity SKUs at stock-out risk in Iberia, prioritize replenishment."),
    "top 10 skus by revenue in the last 7 days": (
        """SELECT sku_id, brand, category, ROUND(SUM(revenue),0) AS revenue_7d,
                  SUM(units) AS units_7d
           FROM {c}.g_sales_enriched
           WHERE event_ts >= current_timestamp() - INTERVAL 7 DAYS
           GROUP BY sku_id, brand, category ORDER BY revenue_7d DESC LIMIT 10""",
        "Best-selling SKUs by revenue over the trailing 7 days."),
    "which campaigns are underperforming and for which audience?": (
        """SELECT campaign_id, campaign_type, audience_segment, ROUND(cvr,4) AS cvr,
                  ROUND(type_avg_cvr,4) AS type_avg_cvr, ROUND(cvr_vs_type_pct,3) AS vs_type
           FROM {c}.g_campaign_performance WHERE performance_flag='underperforming'
           ORDER BY cvr_vs_type_pct ASC LIMIT 20""",
        "Campaigns converting well below their type benchmark, by audience."),
    "where is margin most at risk from markdowns?": (
        """SELECT region, brand, category, COUNT(*) AS skus_at_risk,
                  ROUND(AVG(gross_margin_pct),3) AS avg_margin, ROUND(AVG(stock_age_days),0) AS avg_age
           FROM {c}.g_inventory_health WHERE margin_at_risk_flag=1
           GROUP BY region, brand, category ORDER BY skus_at_risk DESC LIMIT 20""",
        "High-margin, aged inventory concentrations most exposed to markdown erosion."),
    "what changed in the last 15 minutes?": (
        """SELECT region, brand, category, ROUND(rev_15m,0) AS rev_15m, units_15m,
                  ROUND(rev_change_pct,2) AS rev_change_pct, units_delta
           FROM {c}.g_realtime_pulse WHERE units_15m>0
           ORDER BY rev_15m DESC LIMIT 25""",
        "The last-15-minute movers vs the prior comparable window."),
}


@lru_cache(maxsize=1)
def _endpoints() -> tuple[str, str]:
    cfg = load()["copilot"]
    return cfg["model_endpoint"], cfg["fallback_model_endpoint"]


def _fm_client():
    """OpenAI-compatible client hitting Databricks Foundation Model API."""
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.core import Config

    # Inside a Databricks App the SDK picks up injected creds; locally it uses
    # the demo profile.
    if os.getenv("DATABRICKS_HOST"):
        w = WorkspaceClient()
    else:
        w = WorkspaceClient(config=Config(profile=load()["databricks"]["profile"]))
    return w.serving_endpoints.get_open_ai_client()


def _fallback_lookup(question: str) -> tuple[str, str] | None:
    q = question.strip().lower()
    if q in _FALLBACK:
        return _FALLBACK[q]
    # loose contains-match on keywords
    for key, val in _FALLBACK.items():
        overlap = len(set(q.split()) & set(key.split()))
        if overlap >= max(3, len(key.split()) // 2):
            return val
    return None


def nl_to_sql(question: str, prefix: str) -> dict:
    """Return {sql, explanation, engine}. Never raises, always usable live.

    For the CURATED prebuilt questions we use the hand-written fallback SQL first
    (guaranteed correct + returns rows), so the one-click demo chips never fail on
    a model hallucination. Free-form questions go to the Foundation Model."""
    fb = _fallback_lookup(question)
    if fb:
        sql_tmpl, expl = fb
        return {"sql": sql_tmpl.format(c=prefix), "explanation": expl,
                "engine": "curated"}

    # Free-form question → try the model first.
    try:
        client = _fm_client()
        model, fallback = _endpoints()
        sys_prompt = (
            "You are a senior retail analytics engineer. Convert the user's question "
            "into ONE Databricks SQL SELECT query over the schema below. Return STRICT "
            "JSON: {\"sql\": \"...\", \"explanation\": \"...\"}. The SQL must be SELECT-only, "
            "reference tables by bare name (no catalog/schema prefix), and include LIMIT.\n"
            "RULES TO AVOID EMPTY RESULTS:\n"
            "- Use ONLY the exact column names in the schema. Never invent columns "
            "(e.g. there is no generic 'lifecycle status = active'; the column is "
            "lifecycle_status with values new/core/trending/declining/markdown/discontinued).\n"
            "- Do NOT stack many narrow numeric filters. Prefer ORDER BY over hard "
            "thresholds (e.g. for 'low stock high demand' use "
            "stock_risk_flag='stockout_risk' AND units_7d>0 ORDER BY units_7d DESC, "
            "not on_hand<10 AND revenue>1000).\n"
            "- stock_risk_flag values: healthy/stockout_risk/aged/overstock. "
            "performance_flag values: on_plan/underperforming/overperforming.\n"
            "- Keep filters minimal and lean on ORDER BY + LIMIT so a demo always "
            "returns rows.\n"
            f"\nSCHEMA:\n{GOLD_SCHEMA_DOC}"
        )
        for m in (model, fallback):
            try:
                resp = client.chat.completions.create(
                    model=m,
                    messages=[{"role": "system", "content": sys_prompt},
                              {"role": "user", "content": question}],
                    temperature=0.0, max_tokens=600,
                )
                content = resp.choices[0].message.content
                data = _extract_json(content)
                sql = _sanitize_sql(data["sql"], prefix)
                return {"sql": sql, "explanation": data.get("explanation", ""),
                        "engine": f"foundation-model:{m}"}
            except Exception:
                continue
    except Exception:
        pass

    # Deterministic fallback.
    fb = _fallback_lookup(question)
    if fb:
        sql_tmpl, expl = fb
        return {"sql": sql_tmpl.format(c=prefix), "explanation": expl,
                "engine": "rules-fallback"}
    # Generic safe default.
    return {
        "sql": f"SELECT region, brand, ROUND(SUM(revenue),0) AS revenue, SUM(units) AS units\n"
               f"FROM {prefix}.g_sales_enriched\n"
               f"WHERE event_ts >= current_timestamp() - INTERVAL 7 DAYS\n"
               f"GROUP BY region, brand ORDER BY revenue DESC LIMIT 25",
        "explanation": "I couldn't reach the model and this question isn't in the "
                       "prebuilt set, so here's a safe revenue-by-region-and-brand view "
                       "for the last 7 days.",
        "engine": "rules-fallback-default",
    }


def summarize(question: str, columns: list[str], rows: list[tuple]) -> str:
    """Executive one-paragraph narrative of a result set. Falls back to a
    deterministic template if the model is unreachable."""
    preview = [dict(zip(columns, r)) for r in rows[:12]]
    try:
        client = _fm_client()
        model, fallback = _endpoints()
        prompt = (
            "You are briefing a retail C-level executive. In 2-3 crisp sentences, "
            "summarize what this query result means for the business and the single "
            "most important action. Be specific with numbers. No preamble.\n\n"
            f"Question: {question}\nColumns: {columns}\nRows (sample): "
            f"{json.dumps(preview, default=str)}"
        )
        for m in (model, fallback):
            try:
                resp = client.chat.completions.create(
                    model=m, messages=[{"role": "user", "content": prompt}],
                    temperature=0.2, max_tokens=220)
                return resp.choices[0].message.content.strip()
            except Exception:
                continue
    except Exception:
        pass
    n = len(rows)
    return (f"Returned {n} row(s) for “{question}”. Review the top rows for the "
            f"largest values and cross-check with the Real-Time Pulse and Inventory "
            f"panels to confirm the driver before acting.")


# --- helpers -----------------------------------------------------------------
def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError("no JSON in model output")
    return json.loads(m.group(0))


_FORBIDDEN = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|TRUNCATE|ALTER|CREATE|MERGE|GRANT|COPY)\b",
                        re.IGNORECASE)


def _sanitize_sql(sql: str, prefix: str) -> str:
    sql = sql.strip().rstrip(";")
    if _FORBIDDEN.search(sql):
        raise ValueError("non-SELECT statement rejected")
    if not re.match(r"^\s*(WITH|SELECT)\b", sql, re.IGNORECASE):
        raise ValueError("not a SELECT")
    # Prefix bare gold table names with catalog.schema.
    def repl(m):
        return f"{prefix}.{m.group(1)}"
    sql = re.sub(r"\b(g_[a-z_]+|recommendation_features)\b(?!\.)",
                 lambda m: f"{prefix}.{m.group(1)}"
                 if not sql[:m.start()].rstrip().endswith(".") else m.group(0), sql)
    # Guard: ensure a LIMIT.
    if not re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
        sql += "\nLIMIT 200"
    return sql
