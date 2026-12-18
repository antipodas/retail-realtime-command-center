-- AUTO-GENERATED from sql/04_optimize.sql by scripts/render_job_sql.py.
-- Do not edit; edit the source in sql/ and re-render.

-- =============================================================================
-- 04_optimize.sql, Optimize gold serving tables for the low-latency read path.
-- OPTIMIZE compacts small files; liquid clustering keys were set at CTAS time
-- (CLUSTER BY) so we just trigger clustering + compaction, then ANALYZE for CBO.
-- =============================================================================

OPTIMIZE retail_rt_demo.nimbus.g_sales_enriched;
OPTIMIZE retail_rt_demo.nimbus.g_exec_kpis_hourly;
OPTIMIZE retail_rt_demo.nimbus.g_conversion_funnel;
OPTIMIZE retail_rt_demo.nimbus.g_inventory_health;
OPTIMIZE retail_rt_demo.nimbus.g_campaign_performance;
OPTIMIZE retail_rt_demo.nimbus.g_fulfillment_pressure;
OPTIMIZE retail_rt_demo.nimbus.g_realtime_pulse;
OPTIMIZE retail_rt_demo.nimbus.g_location_dim;

-- Refresh statistics so the cost-based optimizer picks tight plans (helps the
-- benchmark numbers and keeps interactive filters snappy).
ANALYZE TABLE retail_rt_demo.nimbus.g_sales_enriched COMPUTE STATISTICS FOR ALL COLUMNS;
ANALYZE TABLE retail_rt_demo.nimbus.g_exec_kpis_hourly COMPUTE STATISTICS FOR ALL COLUMNS;
ANALYZE TABLE retail_rt_demo.nimbus.g_conversion_funnel COMPUTE STATISTICS FOR ALL COLUMNS;
ANALYZE TABLE retail_rt_demo.nimbus.g_inventory_health COMPUTE STATISTICS FOR ALL COLUMNS;
ANALYZE TABLE retail_rt_demo.nimbus.g_campaign_performance COMPUTE STATISTICS FOR ALL COLUMNS;

-- NOTE: table SET TAGS were removed, this metastore enforces a tag policy that
-- rejects free-form values for the 'demo' key. Re-add governance tags here if
-- your metastore's tag policy allows them.
