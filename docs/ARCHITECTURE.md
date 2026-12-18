# 🏗️ Architecture, Nimbus Group Real-Time Retail Command Center

## Component breakdown

| Layer | Component | Tech | Notes |
|-------|-----------|------|-------|
| Generation | `data_gen/generate.py` | Python + NumPy | Configurable, seeded, vectorized synthetic data + scripted storyline. Local. |
| Landing | UC **Volume** `retail_rt_demo.nimbus.raw_landing` | Unity Catalog Volume | Parquet staging (staging only, not served). |
| Bronze | 9 managed tables | Delta / UC managed | Loaded via `COPY INTO` from the volume. Written once at setup. |
| Gold (serving) | `g_*` tables | Delta / UC managed, liquid-clustered | Pre-joined & pre-aggregated. **The only tables the app reads.** OPTIMIZE + ANALYZE applied. |
| Serving path | `databricks-sql-connector` | Serverless SQL Warehouse | Low-latency, high-concurrency reads, the **Real-Time Lakehouse** path. |
| App | Streamlit **Databricks App** | Streamlit + Plotly | 8 sections + AI copilot. Reads gold via the connector. |
| Copilot | NL→SQL + narrative | **Databricks Foundation Model API** | Schema-grounded, SELECT-only; deterministic fallback. |
| Orchestration | Databricks **Asset Bundle** | `databricks.yml` + `bundle/` | Job (bronze→gold→optimize) + notebook + app. Read-path validation runs from `deploy.py` on the serving warehouse, because Jobs cannot run SQL tasks on a Real-Time warehouse. All → the profile in `RT_PROFILE` (default `demo`). |
| Benchmark | `scripts/benchmark.py` | Python | Real measured p50/p95/p99 + concurrency; writes `benchmarks/`. |

## Data flow

```
data_gen/generate.py ──Parquet──▶ Volume(raw_landing)
        │                              │  COPY INTO
        │ manifest.json                ▼
        │ (storyline)             BRONZE (9 managed tables)
        ▼                              │  CTAS (03_gold_serving.sql)
  docs / validation                    ▼
                                   GOLD  g_sales_enriched, g_exec_kpis_hourly,
                                         g_conversion_funnel, g_inventory_health,
                                         g_fulfillment_pressure/_nodes,
                                         g_campaign_performance, g_realtime_pulse,
                                         g_location_dim
                                         │  OPTIMIZE + ANALYZE + TAGS (04)
                                         ▼
                                   Serverless SQL Warehouse
                                         │  databricks-sql-connector
                                         ▼
                                   Streamlit Databricks App ── FM API (copilot)
```

## Serving flow (the read path)

1. The app renders a query from `app/lib/queries.py` (the single query library,
   shared with the benchmark harness).
2. `app/lib/data_access.py` adds Streamlit caching (short TTL) and, if the
   warehouse is unreachable, a clearly-badged **offline demo** fallback.
3. `app/lib/db.py` resolves credentials (app-injected env → local `demo`
   profile) and executes via `databricks-sql-connector`.
4. Gold tables are pre-shaped so each read is small and selective: pre-aggregated
   KPIs (`g_exec_kpis_hourly`), pre-joined facts (`g_sales_enriched`,
   `g_inventory_health`), and a materialized 15-minute delta (`g_realtime_pulse`).

## Why this respects the Real-Time Lakehouse positioning

- **Read-heavy, analytics-oriented serving.** No updates/deletes/writes on the
  serving side, gold is derived from bronze and read by the app. The demo never
  designs around row-level mutation of served data.
- **Serverless-first.** Warehouse auto-selected as serverless; the build job runs
  on serverless SQL.
- **UC managed tables only.** No external tables; no dependency on external table
  paths. Everything is governed and taggable.
- **Separation of prep and serving.** Bronze/gold build is a bundle **job**; the
  app is a separate **app** resource. They scale independently.
- **Selective, pre-shaped reads.** Liquid clustering keys chosen for the app's
  filter columns (region/brand/date, region/stock_risk_flag, etc.).

## Prep vs serving warehouses (Real-Time Lakehouse reality)

Discovered during deployment and now designed-in: **Real-Time Lakehouse warehouses are
read-optimized and reject write/load operations** (`COPY INTO`, `TRUNCATE`,
`OPTIMIZE`, `ANALYZE`). This is the whole point of RT, it serves reads fast.

So the demo uses two classes of warehouse:

| Warehouse | Engine | Used for |
|-----------|--------|----------|
| Serverless Starter | Standard DBSQL | **Prep**: bronze/gold CTAS (`read_files`), OPTIMIZE, ANALYZE (`config.databricks.prep_warehouse_id`) |
| Real-Time Warehouse (Small) | Real-Time Lakehouse | **Serving**: the app's default low-latency read path (`config.databricks.warehouse_id`) |

Bronze uses `CREATE OR REPLACE TABLE ... AS SELECT * FROM read_files(...)` (no
`COPY INTO`/`TRUNCATE`), and timestamps are written as Parquet `TIMESTAMP(us)`
(Photon rejects `TIMESTAMP(nanos)`). The benchmark's `--compare` mode measures
both warehouses to tell the DBSQL → RT-Small serving story.

## Auth model

| Context | How creds resolve |
|---------|-------------------|
| Local (scripts, benchmark, `run_demo.sh`) | `databricks-sdk`/connector via the profile in `RT_PROFILE` (default `demo`, OAuth U2M). |
| Deployed app | App service principal, platform injects `DATABRICKS_HOST` + OAuth token; the attached `sql-warehouse` resource grants `CAN_USE`. `app/lib/db.py` reads the injected warehouse id, or discovers a warehouse via the SDK as a fallback. |

## Constraints & assumptions

- Requires a CLI profile (`demo` by default, or `RT_PROFILE`) authenticated once via `databricks auth login`.
- Assumes permission to create catalog `retail_rt_demo` (or reuse an existing catalog
  by editing `config/demo.yaml`).
- The copilot assumes a Foundation Model endpoint (`databricks-claude-sonnet-4-5`,
  fallback `databricks-meta-llama-3-3-70b-instruct`); if neither is available the
  deterministic rules engine answers the prebuilt questions.
- Data freshness in this demo is "rebuild on demand"; the same serving path
  extends to streaming ingestion + incremental gold without app changes.
- `g_realtime_pulse` is materialized at build time relative to the data's max
  timestamp, which the generator anchors to *now*, so the storyline always lands
  in the last-15-minute window at demo time.
