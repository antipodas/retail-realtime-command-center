-- AUTO-GENERATED from sql/02_bronze_tables.sql by scripts/render_job_sql.py.
-- Do not edit; edit the source in sql/ and re-render.

-- =============================================================================
-- 02_bronze_tables.sql, Managed bronze tables loaded from the raw volume.
--
-- IMPORTANT: run this on a STANDARD serverless SQL warehouse (the PREP path),
-- NOT on a Real-Time Lakehouse warehouse, RT is read-optimized and does not support
-- COPY INTO / TRUNCATE (write/load ops). We use CREATE OR REPLACE TABLE AS
-- SELECT ... FROM read_files(...) which reads the landed Parquet and writes a
-- managed Delta table in one idempotent statement (no COPY INTO, no TRUNCATE).
--
-- Serving (the app + benchmark) then reads the GOLD tables from RT. This keeps
-- prep and serving cleanly separated, exactly the Real-Time Lakehouse pattern.
-- =============================================================================

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.product_catalog AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/product_catalog',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.store_dimension AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/store_dimension',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.digital_channel_dimension AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/digital_channel_dimension',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.sales_facts AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/sales_facts',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.customer_behavior_events AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/customer_behavior_events',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.inventory_snapshot AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/inventory_snapshot',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.campaign_events AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/campaign_events',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.fulfillment_signals AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/fulfillment_signals',
                           format => 'parquet');

CREATE OR REPLACE TABLE retail_rt_demo.nimbus.recommendation_features AS
  SELECT * FROM read_files('/Volumes/retail_rt_demo/nimbus/raw_landing/recommendation_features',
                           format => 'parquet');
