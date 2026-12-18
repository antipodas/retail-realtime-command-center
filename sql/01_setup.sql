-- =============================================================================
-- 01_setup.sql, Unity Catalog scaffolding for the Retail Command Center
-- All objects are UC MANAGED (no external tables). Serverless-first.
-- Placeholders ${catalog} / ${schema} / ${volume} are substituted at runtime
-- by scripts/run_sql.py using values from config/demo.yaml.
-- =============================================================================

-- NOTE: CREATE CATALOG is intentionally omitted. In this deployment the catalog
-- `retail_demo` already exists and is metastore-governed (creating a
-- catalog requires CREATE CATALOG on the metastore, which the demo user may lack).
-- To bootstrap a brand-new catalog instead, uncomment the next statement:
-- CREATE CATALOG IF NOT EXISTS ${catalog}
--   COMMENT 'Real-Time Lakehouse, Nimbus Group Real-Time Retail Command Center demo';

CREATE SCHEMA IF NOT EXISTS ${catalog}.${schema}
  COMMENT 'Governed retail estate: raw bronze, curated gold serving tables.';

-- Volume used to land the synthetic Parquet before COPY INTO managed tables.
CREATE VOLUME IF NOT EXISTS ${catalog}.${schema}.${volume}
  COMMENT 'Raw landing zone for synthetic retail data (staging only).';

-- Engine interaction run-log (app writes here via the prep warehouse).
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.engine_run_log (
  run_ts TIMESTAMP, user_email STRING, page STRING, action STRING,
  warehouse_id STRING, warehouse_name STRING, warehouse_engine STRING,
  queries_run INT, concurrency INT, total_ms DOUBLE, p50_ms DOUBLE, p95_ms DOUBLE,
  throughput_qps DOUBLE, errors INT, sales_rows BIGINT, query_sample STRING
) COMMENT 'App engine interaction / benchmark run-log for cross-engine comparison.';
