-- AUTO-GENERATED from sql/05_validate.sql by scripts/render_job_sql.py.
-- Do not edit; edit the source in sql/ and re-render.

-- =============================================================================
-- 05_validate.sql, Post-load validation. run_sql.py runs each statement and
-- prints results; validate.py asserts on the row-count / integrity outputs.
-- Each check returns a single row: check_name, metric, status.
-- =============================================================================

SELECT 'row_count_product_catalog' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.product_catalog;

SELECT 'row_count_sales_facts' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.sales_facts;

SELECT 'row_count_gold_sales_enriched' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.g_sales_enriched;

-- Referential integrity: every sale must resolve to a product.
SELECT 'orphan_sales_no_product' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END AS status
FROM retail_rt_demo.nimbus.sales_facts s
LEFT JOIN retail_rt_demo.nimbus.product_catalog p USING (sku_id)
WHERE p.sku_id IS NULL;

-- Storyline sanity: there must be a demand spike in the last 15 minutes.
SELECT 'storyline_demand_spike_present' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 100 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.sales_facts, (SELECT max(event_ts) t FROM retail_rt_demo.nimbus.sales_facts)
WHERE event_ts >= t - INTERVAL 15 MINUTES;

-- Storyline sanity: stock-out risk rows exist.
SELECT 'storyline_stockout_risk_present' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.inventory_snapshot
WHERE stock_risk_flag = 'stockout_risk';

-- Storyline sanity: at least one underperforming campaign.
SELECT 'storyline_underperforming_campaign' AS check_name, COUNT(*) AS metric,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM retail_rt_demo.nimbus.g_campaign_performance
WHERE performance_flag = 'underperforming';

-- Gold freshness: latest gold event within the history window.
SELECT 'gold_freshness_days' AS check_name,
       DATEDIFF(current_date(), CAST(max(event_ts) AS DATE)) AS metric,
       CASE WHEN DATEDIFF(current_date(), CAST(max(event_ts) AS DATE)) <= 1 THEN 'PASS' ELSE 'WARN' END AS status
FROM retail_rt_demo.nimbus.g_sales_enriched;
