"""Representative query patterns, the single source of truth used by BOTH the
Streamlit app and the benchmark harness.

Each query is a template string using {c} for the fully-qualified schema prefix
(catalog.schema). Callers render with `.format(c=prefix)` plus named params via
the SQL connector's parameter binding where user input is involved.

Grouped into: EXEC (overview), DRILL (brand/region), PULSE (what changed),
PERSONA (hyperpersonalization), INVENTORY, FULFILLMENT, CAMPAIGN. The BENCH_SUITE
list at the bottom defines what the benchmark harness measures.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# EXECUTIVE OVERVIEW
# ---------------------------------------------------------------------------
EXEC_KPI_HEADLINE = """
SELECT
  SUM(revenue)                         AS revenue,
  SUM(gross_profit)                    AS gross_profit,
  SUM(units)                           AS units,
  SUM(gross_profit)/NULLIF(SUM(revenue),0)   AS margin_pct,
  SUM(revenue_at_returns_risk)         AS revenue_at_returns_risk
FROM {c}.g_exec_kpis_hourly
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_exec_kpis_hourly) - INTERVAL {days} DAYS
"""

EXEC_REVENUE_TREND = """
SELECT event_hour, SUM(revenue) AS revenue, SUM(gross_profit) AS gross_profit,
       SUM(gross_profit)/NULLIF(SUM(revenue),0) AS margin_pct
FROM {c}.g_exec_kpis_hourly
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_exec_kpis_hourly) - INTERVAL {days} DAYS
GROUP BY event_hour ORDER BY event_hour
"""

EXEC_REGION_MIX = """
SELECT region, SUM(revenue) AS revenue, SUM(units) AS units,
       SUM(gross_profit)/NULLIF(SUM(revenue),0) AS margin_pct
FROM {c}.g_exec_kpis_hourly
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_exec_kpis_hourly) - INTERVAL {days} DAYS
GROUP BY region ORDER BY revenue DESC
"""

EXEC_CONVERSION_TREND = """
SELECT event_date, SUM(purchases)/NULLIF(SUM(views),0) AS conversion_rate,
       SUM(views) AS views, SUM(purchases) AS purchases
FROM {c}.g_conversion_funnel
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_conversion_funnel) - INTERVAL {days} DAYS
GROUP BY event_date ORDER BY event_date
"""

# ---------------------------------------------------------------------------
# BRAND / REGION DRILL-DOWN  (parameterized filters)
# ---------------------------------------------------------------------------
DRILL_SALES = """
SELECT brand, region, channel_type,
       SUM(revenue) AS revenue, SUM(units) AS units,
       AVG(avg_discount) AS avg_discount,
       SUM(gross_profit)/NULLIF(SUM(revenue),0) AS margin_pct
FROM {c}.g_exec_kpis_hourly
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_exec_kpis_hourly) - INTERVAL {days} DAYS
  {brand_filter} {region_filter} {channel_filter}
GROUP BY brand, region, channel_type
ORDER BY revenue DESC
"""

# ---------------------------------------------------------------------------
# REAL-TIME PULSE, what changed in the last 15 minutes
# ---------------------------------------------------------------------------
PULSE_MOVERS = """
SELECT region, brand, category, rev_15m, units_15m, rev_prev,
       rev_change_pct, units_delta
FROM {c}.g_realtime_pulse
WHERE units_15m > 0
ORDER BY rev_15m DESC
LIMIT 40
"""

PULSE_ANOMALIES = """
SELECT region, brand, category, rev_15m, rev_prev, rev_change_pct, units_delta
FROM {c}.g_realtime_pulse
WHERE (rev_change_pct > 0.5 OR rev_change_pct IS NULL) AND rev_15m > 0
ORDER BY rev_15m DESC
LIMIT 20
"""

# ---------------------------------------------------------------------------
# HYPERPERSONALIZATION
# ---------------------------------------------------------------------------
PERSONA_SEGMENTS = """
SELECT segment_id,
       SUM(views) AS views, SUM(adds) AS adds, SUM(purchases) AS purchases,
       SUM(purchases)/NULLIF(SUM(views),0) AS conversion_rate,
       SUM(adds)/NULLIF(SUM(views),0) AS add_to_cart_rate
FROM {c}.g_conversion_funnel
WHERE event_date >= (SELECT MAX(event_date) FROM {c}.g_conversion_funnel) - INTERVAL {days} DAYS
  {region_filter}
GROUP BY segment_id ORDER BY purchases DESC
"""

PERSONA_STOCK_AWARE_OFFERS = """
-- Stock-aware targeting: for a segment's top brand affinities, recommend SKUs
-- that are BOTH high-margin AND have healthy available-to-promise.
SELECT h.brand, h.category, h.sku_id, h.gross_margin_pct,
       h.available_to_promise, h.units_7d, h.region
FROM {c}.g_inventory_health h
WHERE h.stock_risk_flag = 'healthy'
  AND h.available_to_promise > 8
  AND h.gross_margin_pct > 0.5
  {brand_filter} {region_filter}
ORDER BY h.gross_margin_pct DESC, h.units_7d DESC
LIMIT 25
"""

PERSONA_SEGMENT_BRAND = """
SELECT segment_id, brand_affinity, propensity_score, conversion_rate,
       add_to_cart_rate, sessions
FROM {c}.recommendation_features
ORDER BY propensity_score DESC
LIMIT 40
"""

# ---------------------------------------------------------------------------
# PRODUCT & INVENTORY INTELLIGENCE
# ---------------------------------------------------------------------------
INV_BEST_SELLERS = """
SELECT sku_id, brand, category, SUM(revenue_7d) AS revenue_7d, SUM(units_7d) AS units_7d
FROM {c}.g_inventory_health
{region_filter}
GROUP BY sku_id, brand, category
ORDER BY units_7d DESC LIMIT 25
"""

INV_LOW_STOCK_HIGH_DEMAND = """
SELECT sku_id, brand, category, region, available_to_promise, units_7d,
       days_of_cover, gross_margin_pct, stock_risk_flag
FROM {c}.g_inventory_health
WHERE stock_risk_flag = 'stockout_risk' AND units_7d > 0
  {region_filter}
ORDER BY units_7d DESC, days_of_cover ASC
LIMIT 30
"""

INV_MARGIN_AT_RISK = """
SELECT sku_id, brand, category, region, stock_age_days, gross_margin_pct,
       on_hand, list_price
FROM {c}.g_inventory_health
WHERE margin_at_risk_flag = 1
  {region_filter}
ORDER BY stock_age_days DESC, gross_margin_pct DESC
LIMIT 30
"""

INV_MARKDOWN_CANDIDATES = """
SELECT sku_id, brand, category, region, stock_age_days, on_hand,
       days_of_cover, gross_margin_pct
FROM {c}.g_inventory_health
WHERE stock_age_days > 100 AND days_of_cover > 30
  {region_filter}
ORDER BY on_hand DESC LIMIT 30
"""

# Stock lookup by product attributes (fast, selective, a Real-Time Lakehouse sweet spot)
INV_STOCK_LOOKUP = """
SELECT sku_id, brand, category, region, available_to_promise, on_hand,
       stock_risk_flag, days_of_cover
FROM {c}.g_inventory_health
WHERE 1=1 {brand_filter} {category_filter} {region_filter}
ORDER BY available_to_promise ASC
LIMIT 100
"""

# ---------------------------------------------------------------------------
# FULFILLMENT
# ---------------------------------------------------------------------------
FULFILLMENT_REGION = """
SELECT region, nodes, avg_delay_risk, max_delay_risk, total_backlog,
       avg_labor_pressure, avg_shipping_pressure, avg_on_time_pct, pressure_index
FROM {c}.g_fulfillment_pressure
ORDER BY pressure_index DESC
"""

FULFILLMENT_NODES = """
SELECT node_id, node_type, region, pick_pack_backlog, labor_pressure,
       shipping_pressure, delay_risk, on_time_pct
FROM {c}.g_fulfillment_nodes
{region_filter}
ORDER BY delay_risk DESC LIMIT 40
"""

# ---------------------------------------------------------------------------
# CAMPAIGN
# ---------------------------------------------------------------------------
CAMPAIGN_PERF = """
SELECT campaign_id, campaign_type, audience_segment, channel_id, brand,
       exposures, clicks, conversions, ctr, cvr, cvr_vs_type_pct,
       performance_flag, attributed_revenue
FROM {c}.g_campaign_performance
ORDER BY attributed_revenue DESC
"""

CAMPAIGN_UNDERPERFORMERS = """
SELECT campaign_id, campaign_type, audience_segment, cvr, type_avg_cvr,
       cvr_vs_type_pct, attributed_revenue
FROM {c}.g_campaign_performance
WHERE performance_flag = 'underperforming'
ORDER BY cvr_vs_type_pct ASC
"""

CAMPAIGN_BY_AUDIENCE = """
SELECT audience_segment, SUM(exposures) AS exposures, SUM(conversions) AS conversions,
       SUM(conversions)/NULLIF(SUM(clicks),0) AS cvr, SUM(attributed_revenue) AS revenue
FROM {c}.g_campaign_performance
GROUP BY audience_segment ORDER BY revenue DESC
"""

# ---------------------------------------------------------------------------
# SIGNATURE SCENARIO, "Why are conversions dropping for Aurora-like products in
# Northern Europe?" A single query that stitches the story together.
# ---------------------------------------------------------------------------
# Uses {region}/{brand} format placeholders (escaped literals) rather than bound
# :params, Spark Connect on RT fails to parse named params reused across CTEs.
SCENARIO_CONVERSION_DROP = """
WITH funnel AS (
  SELECT event_date,
         SUM(purchases)/NULLIF(SUM(views),0) AS conv
  FROM {c}.g_conversion_funnel
  WHERE region = '{region}' AND brand_affinity = '{brand}'
  GROUP BY event_date
),
stock AS (
  SELECT COUNT(*) AS stockout_skus
  FROM {c}.g_inventory_health
  WHERE region = '{region}' AND brand = '{brand}' AND stock_risk_flag = 'stockout_risk'
),
camp AS (
  SELECT COUNT(*) AS underperforming_campaigns
  FROM {c}.g_campaign_performance
  WHERE brand = '{brand}' AND performance_flag = 'underperforming'
),
ship AS (
  SELECT avg_delay_risk, pressure_index
  FROM {c}.g_fulfillment_pressure WHERE region = '{region}'
)
SELECT
  (SELECT conv FROM funnel ORDER BY event_date DESC LIMIT 1)  AS conv_today,
  (SELECT AVG(conv) FROM funnel)                              AS conv_avg,
  (SELECT stockout_skus FROM stock)                           AS stockout_skus,
  (SELECT underperforming_campaigns FROM camp)                AS underperforming_campaigns,
  (SELECT pressure_index FROM ship)                           AS fulfillment_pressure
"""

# ---------------------------------------------------------------------------
# BENCHMARK SUITE, representative patterns, weighted by app frequency.
# name -> (template, params-for-render). The harness renders {c} and any {days}.
# ---------------------------------------------------------------------------
BENCH_SUITE: list[dict] = [
    {"name": "exec_kpi_headline",      "sql": EXEC_KPI_HEADLINE,      "fmt": {"days": 7},  "weight": 5,
     "desc": "Executive KPI headline (pre-aggregated scan)"},
    {"name": "exec_revenue_trend",     "sql": EXEC_REVENUE_TREND,     "fmt": {"days": 14}, "weight": 4,
     "desc": "Hourly revenue/margin trend"},
    {"name": "exec_region_mix",        "sql": EXEC_REGION_MIX,        "fmt": {"days": 7},  "weight": 3,
     "desc": "Revenue mix by region"},
    {"name": "conversion_trend",       "sql": EXEC_CONVERSION_TREND,  "fmt": {"days": 14}, "weight": 3,
     "desc": "Daily conversion-rate trend"},
    {"name": "pulse_movers",           "sql": PULSE_MOVERS,           "fmt": {},           "weight": 5,
     "desc": "Last-15-min movers (real-time pulse)"},
    {"name": "pulse_anomalies",        "sql": PULSE_ANOMALIES,        "fmt": {},           "weight": 4,
     "desc": "Anomaly cards (surging cells)"},
    {"name": "persona_segments",       "sql": PERSONA_SEGMENTS,       "fmt": {"days": 7, "region_filter": ""}, "weight": 3,
     "desc": "Segment funnel for personalization"},
    {"name": "persona_stock_aware",    "sql": PERSONA_STOCK_AWARE_OFFERS, "fmt": {"brand_filter": "", "region_filter": ""}, "weight": 3,
     "desc": "Stock-aware offer candidates (selective read)"},
    {"name": "inv_low_stock_high_demand", "sql": INV_LOW_STOCK_HIGH_DEMAND, "fmt": {"region_filter": ""}, "weight": 4,
     "desc": "Low-stock high-demand items"},
    {"name": "inv_margin_at_risk",     "sql": INV_MARGIN_AT_RISK,     "fmt": {"region_filter": ""}, "weight": 3,
     "desc": "Margin-at-risk inventory"},
    {"name": "inv_stock_lookup",       "sql": INV_STOCK_LOOKUP,       "fmt": {"brand_filter": "", "category_filter": "", "region_filter": ""}, "weight": 5,
     "desc": "Stock lookup by attributes (point-ish, high concurrency)"},
    {"name": "fulfillment_region",     "sql": FULFILLMENT_REGION,     "fmt": {},           "weight": 3,
     "desc": "Fulfillment pressure by region"},
    {"name": "campaign_by_audience",   "sql": CAMPAIGN_BY_AUDIENCE,   "fmt": {},           "weight": 2,
     "desc": "Campaign conversion by audience"},
]
