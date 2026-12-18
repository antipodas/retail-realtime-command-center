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

CREATE OR REPLACE TABLE ${catalog}.${schema}.product_catalog AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/product_catalog',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.store_dimension AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/store_dimension',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.digital_channel_dimension AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/digital_channel_dimension',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.sales_facts AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/sales_facts',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.customer_behavior_events AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/customer_behavior_events',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.inventory_snapshot AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/inventory_snapshot',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.campaign_events AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/campaign_events',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.fulfillment_signals AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/fulfillment_signals',
                           format => 'parquet');

CREATE OR REPLACE TABLE ${catalog}.${schema}.recommendation_features AS
  SELECT * FROM read_files('/Volumes/${catalog}/${schema}/${volume}/recommendation_features',
                           format => 'parquet');
