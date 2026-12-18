-- AUTO-GENERATED from sql/03_gold_serving.sql by scripts/render_job_sql.py.
-- Do not edit; edit the source in sql/ and re-render.

-- =============================================================================
-- 03_gold_serving.sql, Curated GOLD serving tables, optimized for low-latency,
-- high-concurrency reads (the Real-Time Lakehouse serving path). These are the ONLY
-- tables the app queries. They are pre-joined / pre-aggregated so the front end
-- issues cheap, selective reads.
--
-- Naming: g_* = gold serving. All CTAS -> managed Delta.
-- =============================================================================

-- Unified location dimension (stores + digital) so downstream joins are simple.
-- Explicit CASTs keep both UNION branches type-identical (schema inference from
-- read_files can differ between the two source tables, e.g. sqm/store_id).
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_location_dim AS
SELECT CAST(location_id AS STRING) AS location_id,
       CAST(store_id AS STRING)    AS store_id,
       CAST(region AS STRING)      AS region,
       CAST(country AS STRING)     AS country,
       CAST(city AS STRING)        AS city,
       CAST(format AS STRING)      AS format,
       CAST(cluster AS STRING)     AS cluster,
       CAST(omni_share AS DOUBLE)  AS omni_share,
       CAST(channel_type AS STRING) AS channel_type,
       CAST(NULL AS STRING)        AS platform
FROM retail_rt_demo.nimbus.store_dimension
UNION ALL
SELECT CAST(location_id AS STRING),
       CAST(store_id AS STRING),
       CAST(region AS STRING),
       CAST(country AS STRING),
       CAST(city AS STRING),
       CAST(format AS STRING),
       CAST(cluster AS STRING),
       CAST(omni_share AS DOUBLE),
       CAST(channel_type AS STRING),
       CAST(platform AS STRING)
FROM retail_rt_demo.nimbus.digital_channel_dimension;

-- ---------------------------------------------------------------------------
-- g_sales_enriched, sales joined to product + location + derived time buckets.
-- This is the workhorse for revenue/margin/conversion drill-downs.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_sales_enriched
CLUSTER BY (region, brand, event_date) AS
SELECT
  s.event_ts,
  CAST(s.event_ts AS DATE)                                   AS event_date,
  date_trunc('HOUR', s.event_ts)                             AS event_hour,
  s.sku_id, s.brand, s.category, p.subcategory, p.season,
  p.margin_band, p.lifecycle_status,
  s.location_id, s.channel_type,
  l.region, l.country, l.city, l.format, l.cluster,
  s.units, s.unit_list_price, s.discount_pct, s.revenue, s.gross_profit,
  s.returns_risk, s.promotion_flag,
  (s.gross_profit / NULLIF(s.revenue, 0))                    AS realized_margin_pct
FROM retail_rt_demo.nimbus.sales_facts s
LEFT JOIN retail_rt_demo.nimbus.product_catalog p USING (sku_id)
LEFT JOIN retail_rt_demo.nimbus.g_location_dim l USING (location_id);

-- ---------------------------------------------------------------------------
-- g_exec_kpis_hourly, pre-aggregated executive KPIs by hour x region x brand.
-- Powers the exec overview trends with tiny scans.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_exec_kpis_hourly
CLUSTER BY (event_hour, region) AS
SELECT
  event_hour,
  CAST(event_hour AS DATE) AS event_date,
  region, brand, channel_type,
  SUM(revenue)                          AS revenue,
  SUM(gross_profit)                     AS gross_profit,
  SUM(units)                            AS units,
  AVG(discount_pct)                     AS avg_discount,
  AVG(realized_margin_pct)              AS avg_margin,
  SUM(revenue * returns_risk)           AS revenue_at_returns_risk,
  COUNT(*)                              AS order_lines
FROM retail_rt_demo.nimbus.g_sales_enriched
GROUP BY event_hour, CAST(event_hour AS DATE), region, brand, channel_type;

-- ---------------------------------------------------------------------------
-- g_conversion_funnel, segment/region/brand funnel from behavior events.
-- Powers conversion trends + hyperpersonalization panels.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_conversion_funnel
CLUSTER BY (event_date, region, segment_id) AS
SELECT
  CAST(event_ts AS DATE)                AS event_date,
  date_trunc('HOUR', event_ts)          AS event_hour,
  segment_id, region, channel_id, brand_affinity,
  SUM(product_views)                    AS views,
  SUM(basket_adds)                      AS adds,
  SUM(purchases)                        AS purchases,
  SUM(abandoned_cart)                   AS abandoned,
  COUNT(*)                              AS sessions,
  SUM(purchases) / NULLIF(SUM(product_views), 0)  AS conversion_rate,
  SUM(basket_adds) / NULLIF(SUM(product_views), 0) AS add_to_cart_rate
FROM retail_rt_demo.nimbus.customer_behavior_events
GROUP BY 1, 2, segment_id, region, channel_id, brand_affinity;

-- ---------------------------------------------------------------------------
-- g_inventory_health, inventory joined to product with demand signal so we can
-- surface "low-stock high-demand" and "margin at risk" instantly.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_inventory_health
CLUSTER BY (region, stock_risk_flag) AS
WITH recent_demand AS (
  -- Demand over the trailing 7 days RELATIVE TO THE FRESHEST SALE, not to
  -- current_timestamp(). Synthetic data is anchored to build time, so anchoring
  -- to "now" made units_7d/revenue_7d collapse to 0 once the data aged past a
  -- week (empty inventory pages). Relative-to-data keeps them populated forever.
  SELECT sku_id, SUM(units) AS units_7d, SUM(revenue) AS revenue_7d
  FROM retail_rt_demo.nimbus.g_sales_enriched
  WHERE event_ts >= (SELECT MAX(event_ts) FROM retail_rt_demo.nimbus.g_sales_enriched) - INTERVAL 7 DAYS
  GROUP BY sku_id
)
SELECT
  i.snapshot_ts, i.sku_id, p.brand, p.category, p.subcategory,
  p.margin_band, p.gross_margin_pct, p.lifecycle_status, p.list_price,
  i.location_id, i.region,
  i.on_hand, i.reserved, i.available_to_promise, i.inbound,
  i.stock_age_days, i.stock_risk_flag,
  COALESCE(d.units_7d, 0)               AS units_7d,
  COALESCE(d.revenue_7d, 0.0)           AS revenue_7d,
  -- days of cover: ATP / avg daily demand (guard div by zero)
  i.available_to_promise / NULLIF(COALESCE(d.units_7d, 0) / 7.0, 0) AS days_of_cover,
  -- margin-at-risk score: high-margin + aged/markdown = risk of value erosion
  CASE WHEN i.stock_age_days > 120 AND p.gross_margin_pct > 0.5 THEN 1 ELSE 0 END AS margin_at_risk_flag
FROM retail_rt_demo.nimbus.inventory_snapshot i
LEFT JOIN retail_rt_demo.nimbus.product_catalog p USING (sku_id)
LEFT JOIN recent_demand d USING (sku_id);

-- ---------------------------------------------------------------------------
-- g_fulfillment_pressure, node signals rolled up to region with a ranked score.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_fulfillment_pressure AS
SELECT
  region,
  COUNT(*)                              AS nodes,
  AVG(delay_risk)                       AS avg_delay_risk,
  MAX(delay_risk)                       AS max_delay_risk,
  SUM(pick_pack_backlog)                AS total_backlog,
  AVG(labor_pressure)                   AS avg_labor_pressure,
  AVG(shipping_pressure)                AS avg_shipping_pressure,
  AVG(on_time_pct)                      AS avg_on_time_pct,
  -- composite pressure index 0..1
  (0.4*AVG(delay_risk) + 0.3*AVG(shipping_pressure) + 0.3*AVG(labor_pressure)) AS pressure_index
FROM retail_rt_demo.nimbus.fulfillment_signals
GROUP BY region;

-- Keep node-level too (for drill-down cards).
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_fulfillment_nodes AS
SELECT * FROM retail_rt_demo.nimbus.fulfillment_signals;

-- ---------------------------------------------------------------------------
-- g_campaign_performance, campaign funnel enriched with a plan-vs-actual flag.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_campaign_performance AS
WITH benchmarks AS (
  SELECT campaign_type, AVG(cvr) AS type_avg_cvr, AVG(ctr) AS type_avg_ctr
  FROM retail_rt_demo.nimbus.campaign_events GROUP BY campaign_type
)
SELECT
  c.*,
  b.type_avg_cvr, b.type_avg_ctr,
  (c.cvr - b.type_avg_cvr) / NULLIF(b.type_avg_cvr, 0) AS cvr_vs_type_pct,
  CASE WHEN c.cvr < 0.6 * b.type_avg_cvr THEN 'underperforming'
       WHEN c.cvr > 1.2 * b.type_avg_cvr THEN 'overperforming'
       ELSE 'on_plan' END AS performance_flag
FROM retail_rt_demo.nimbus.campaign_events c
LEFT JOIN benchmarks b USING (campaign_type);

-- ---------------------------------------------------------------------------
-- g_realtime_pulse, the "what changed in the last 15 min / hour" lens.
-- Compares the most recent 15-min window against the prior comparable window.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE retail_rt_demo.nimbus.g_realtime_pulse AS
WITH now_ts AS (SELECT max(event_ts) AS t_now FROM retail_rt_demo.nimbus.sales_facts),
last15 AS (
  SELECT region, brand, category,
         SUM(revenue) AS rev_15m, SUM(units) AS units_15m, COUNT(*) AS lines_15m
  FROM retail_rt_demo.nimbus.g_sales_enriched, now_ts
  WHERE event_ts >= t_now - INTERVAL 15 MINUTES
  GROUP BY region, brand, category
),
prior AS (
  -- prior 15-min window as a naive baseline
  SELECT region, brand, category,
         SUM(revenue) AS rev_prev, SUM(units) AS units_prev
  FROM retail_rt_demo.nimbus.g_sales_enriched, now_ts
  WHERE event_ts >= t_now - INTERVAL 30 MINUTES
    AND event_ts <  t_now - INTERVAL 15 MINUTES
  GROUP BY region, brand, category
)
SELECT
  l.region, l.brand, l.category,
  l.rev_15m, l.units_15m, l.lines_15m,
  COALESCE(p.rev_prev, 0.0) AS rev_prev,
  (l.rev_15m - COALESCE(p.rev_prev, 0)) / NULLIF(COALESCE(p.rev_prev, 0), 0) AS rev_change_pct,
  (l.units_15m - COALESCE(p.units_prev, 0)) AS units_delta
FROM last15 l LEFT JOIN prior p USING (region, brand, category);
