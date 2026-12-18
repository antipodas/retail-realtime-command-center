# Databricks notebook source
# MAGIC %md
# MAGIC # Nimbus Group Real-Time Retail Command Center, End-to-End Pipeline
# MAGIC
# MAGIC **Real-Time Lakehouse demo.** This notebook builds the governed serving
# MAGIC layer from bronze to gold entirely on **serverless SQL**. It is the technical
# MAGIC drill-down companion to the executive app.
# MAGIC
# MAGIC Flow: `raw volume → bronze managed tables → gold serving tables → optimize → validate`.
# MAGIC
# MAGIC > Data prep is deliberately **separated** from the read-heavy serving path.
# MAGIC > The app only ever reads the `g_*` gold tables.

# COMMAND ----------

dbutils.widgets.text("catalog", "retail_demo", "Catalog")
dbutils.widgets.text("schema", "nimbus", "Schema")
dbutils.widgets.text("volume", "raw_landing", "Volume")

CATALOG = dbutils.widgets.get("catalog")
SCHEMA = dbutils.widgets.get("schema")
VOLUME = dbutils.widgets.get("volume")
print(f"Target: {CATALOG}.{SCHEMA}  (volume {VOLUME})")

# COMMAND ----------

# MAGIC %md ## 1. Bronze, managed tables loaded from the raw volume
# MAGIC The synthetic Parquet was uploaded to the volume by `scripts/load_data.py`.

# COMMAND ----------

spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"USE SCHEMA {SCHEMA}")

bronze_tables = [
    "product_catalog", "store_dimension", "digital_channel_dimension",
    "sales_facts", "customer_behavior_events", "inventory_snapshot",
    "campaign_events", "fulfillment_signals", "recommendation_features",
]
for t in bronze_tables:
    path = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}/{t}"
    df = spark.read.parquet(path)
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(t)
    print(f"  loaded {t}: {df.count():,} rows")

# COMMAND ----------

# MAGIC %md ## 2. Gold, curated serving tables (the Real-Time Lakehouse read path)
# MAGIC These are pre-joined / pre-aggregated and liquid-clustered so the app issues
# MAGIC cheap, selective reads. See `sql/03_gold_serving.sql` for the full DDL; here
# MAGIC we invoke it as a parameterized batch for reproducibility.

# COMMAND ----------

# For the notebook path we build the two heaviest gold tables inline as an example;
# the full set is created by sql/03_gold_serving.sql via the bundle job. This keeps
# the notebook readable while remaining a faithful drill-down.

spark.sql(f"""
CREATE OR REPLACE TABLE g_location_dim AS
SELECT location_id, store_id, region, country, city, format, cluster,
       omni_share, channel_type, CAST(NULL AS STRING) AS platform
FROM store_dimension
UNION ALL
SELECT location_id, store_id, region, country, city, format, cluster,
       omni_share, channel_type, platform
FROM digital_channel_dimension
""")

spark.sql(f"""
CREATE OR REPLACE TABLE g_sales_enriched
CLUSTER BY (region, brand, event_date) AS
SELECT s.event_ts, CAST(s.event_ts AS DATE) AS event_date,
       date_trunc('HOUR', s.event_ts) AS event_hour,
       s.sku_id, s.brand, s.category, p.subcategory, p.season,
       p.margin_band, p.lifecycle_status, s.location_id, s.channel_type,
       l.region, l.country, l.city, l.format, l.cluster,
       s.units, s.unit_list_price, s.discount_pct, s.revenue, s.gross_profit,
       s.returns_risk, s.promotion_flag,
       (s.gross_profit / NULLIF(s.revenue,0)) AS realized_margin_pct
FROM sales_facts s
LEFT JOIN product_catalog p USING (sku_id)
LEFT JOIN g_location_dim l USING (location_id)
""")
print("gold: g_location_dim, g_sales_enriched created")

# COMMAND ----------

# MAGIC %md ## 3. Quick validation + the signature scenario
# MAGIC "Why are conversions dropping for Aurora-like products in Northern Europe?"

# COMMAND ----------

display(spark.sql(f"""
SELECT region, brand, SUM(revenue) AS revenue, SUM(units) AS units,
       SUM(gross_profit)/NULLIF(SUM(revenue),0) AS margin_pct
FROM g_sales_enriched
WHERE event_ts >= current_timestamp() - INTERVAL 15 MINUTES
GROUP BY region, brand ORDER BY revenue DESC
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC The full gold build, OPTIMIZE, and validation run as SQL tasks in the bundle
# MAGIC job `retail_build`. This notebook is the readable explainer. ✅
