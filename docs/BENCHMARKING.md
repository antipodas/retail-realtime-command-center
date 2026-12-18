# 📏 Benchmarking, Methodology & How to Rerun

**Principle: we never fabricate measured numbers.** Every figure on the app's
*Performance Proof* page comes from `scripts/benchmark.py` writing
`benchmarks/latest_summary.json`. If the warehouse is unreachable the harness
exits non-zero and writes nothing.

---

## What is measured

Latency is **wall-clock around `cursor.execute()` + `fetchall()`** via the
`databricks-sql-connector`, i.e. exactly what the app experiences end-to-end
(network + queue + compute + fetch), not an internal engine timer.

The suite is `app/lib/queries.BENCH_SUITE`, the **same query library the app
uses**, so the benchmark reflects real app patterns, weighted by how often the app
issues each one:

| Query | Represents |
|-------|------------|
| `exec_kpi_headline` | Executive KPI headline (pre-aggregated scan) |
| `exec_revenue_trend` | Hourly revenue/margin trend |
| `exec_region_mix` | Revenue mix by region |
| `conversion_trend` | Daily conversion-rate trend |
| `pulse_movers` / `pulse_anomalies` | Real-time last-15-min lens |
| `persona_segments` / `persona_stock_aware` | Personalization |
| `inv_low_stock_high_demand` / `inv_margin_at_risk` | Inventory intelligence |
| `inv_stock_lookup` | Stock lookup by attributes (selective, high-concurrency) |
| `fulfillment_region` | Fulfillment pressure |
| `campaign_by_audience` | Campaign conversion by audience |

---

## Latency methodology

1. Resolve connectivity (probe `SELECT 1`). Abort if it fails.
2. For each query: run `--warmup` times (**discarded**, warms cache/plan), then
   `--iters` times (**measured**, in ms).
3. Report per query: **p50 / p95 / p99**, min, max, mean, rows returned.
4. Report a **weighted p50/p95** across the suite (weights ∝ app frequency) and the
   **cold-start** time (the very first query, reported separately so it never
   contaminates the steady-state percentiles).
5. Percentiles use nearest-rank on the sorted samples.

```bash
python scripts/benchmark.py --iters 20 --warmup 2
```

Output: `benchmarks/runs/latency_<UTC>.json` + `benchmarks/latest_summary.json`.

---

## Warehouse comparison methodology (DBSQL → RT Small)

The demo showcases **two warehouses** so the audience sees a clean head-to-head
on the same governed gold tables and the same query suite:

| Warehouse | Engine | Role |
|-----------|--------|------|
| Serverless Starter | Standard DBSQL | baseline |
| Real-Time Warehouse (Small) | Real-Time Lakehouse | serving (app default) |

```bash
python scripts/benchmark.py --compare --iters 20 --warmup 2
```

This runs the full latency suite against each warehouse in `config.warehouses`
(in order) and writes `benchmarks/comparison_summary.json`, which the app's
**Performance Proof** page renders as a grouped bar (weighted p50/p95 per
warehouse) plus per-warehouse cold starts. Numbers are measured, never claimed.

> **Prep vs serving split (Real-Time Lakehouse reality):** RT warehouses are
> read-optimized and **reject write/load ops** (`COPY INTO`, `TRUNCATE`,
> `OPTIMIZE`). So the bronze/gold build runs on a **standard serverless** prep
> warehouse (`config.databricks.prep_warehouse_id`), and the app + benchmark read
> from RT. This is the intended separation of preparation and serving.

## Concurrency / load methodology

Fires the **light, high-frequency** query mix (`exec_kpi_headline`, `pulse_movers`,
`inv_stock_lookup`, `inv_low_stock_high_demand`, `exec_region_mix`) from a fixed
number of threads for a fixed duration; reports **throughput (QPS)**, error count,
and **tail latency (p50/p95/p99)**.

```bash
python scripts/benchmark.py --concurrency 16 --duration 20
```

Output: `benchmarks/runs/concurrency_<UTC>.json` + `benchmarks/latest_summary.json`.

> If the environment can't sustain meaningful concurrency (e.g. a single small
> warehouse), the test still runs and reports honest numbers at whatever
> concurrency the warehouse allows, it degrades gracefully rather than faking a
> result.

---

## Reading the results

- **Weighted p50/p95** is the headline: the blended steady-state experience of a
  user clicking around the app.
- **Cold start** is the first-query penalty (plan compile, cache warm, possible
  warehouse spin-up). Serverless warehouses that were idle will show a larger cold
  start, call this out honestly.
- **p99** exposes the tail; watch it under concurrency.

The app's *Performance Proof* page renders these directly and offers a **live
probe** button that times a single real round-trip on stage.

---

## Fair-benchmark checklist (say these out loud)

- ✅ Numbers are from `databricks-sql-connector`, app-representative queries.
- ✅ Warehouse size/type is disclosed (serverless; `python scripts/list_warehouses.py`).
- ✅ Warmup vs measured separated; cold start reported separately.
- ✅ Nothing hand-typed; JSON artifacts are kept under `benchmarks/`.
- ⚠️ Absolute latency depends on warehouse size, data scale, and region, rerun in
  the target environment rather than quoting these as universal.
