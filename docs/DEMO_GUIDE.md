# 🎬 Demo Guide, Nimbus Group Real-Time Retail Command Center

How to present the demo for maximum impact. Two timings, a narrative arc, talking
points, and objection handling.

---

## Audience

- **Primary:** C-level / VP retail (CDO, VP Merchandising, VP E-commerce, COO
  supply chain), they care about revenue, margin, speed of decision, and risk.
- **Secondary (same room):** technical buyer / platform lead / lead data engineer
 , they care about governance, serving latency, concurrency, cost, and
  architecture.

The demo is built to satisfy both without switching tools: the exec sees the
command center; the technical buyer drills into SQL, the pipeline notebook, and
the measured benchmark.

---

## Narrative arc

1. **Opening, global retail complexity.** *"You run thousands of stores, multiple
   brands, e-commerce across regions, millions of SKUs that change every few weeks.
   The signals that matter are scattered across systems."*
2. **Tension, spikes, stock pressure, fragmented signals.** Demand moves in
   minutes; stock-outs and fulfillment pressure hit exactly when demand spikes;
   nobody has one governed view fast enough to act.
3. **Reveal, one governed lakehouse.** Everything the command center shows reads
   **governed Unity Catalog gold tables** on a **serverless, read-optimized**
   serving path. One copy, governed, fast.
4. **Wow, near-real-time insight + recommended action.** The Real-Time Pulse
   catches the last-15-minute spike before a human would; the signature scenario
   turns four systems' worth of data into a single root-cause answer; the AI
   analyst answers plain-language questions with governed SQL.
5. **Close, why Databricks + Real-Time Lakehouse.** Governed, serverless, low-latency,
   high-concurrency serving for retail, with measured performance you can rerun.

---

## ⏱️ 7-minute flow (the "wow" cut)

| Time | Page | Say / do |
|------|------|----------|
| 0:00 | **Executive Overview** | "One governed view of the whole estate." Point at the KPI row, the revenue/conversion trends, and the **alert summary**, note the live red alert. |
| 1:30 | **Real-Time Pulse** | "This is the last 15 minutes." Open the top **anomaly card**, the Aurora outerwear spike in Northern Europe. "We saw it before anyone refreshed a report." |
| 3:00 | **Scenario → Conversion Diagnosis** | Pick *Aurora / Northern Europe*, click **Diagnose**. Read the root-cause narrative: conversion is down **because** high-demand SKUs are at stock-out risk + a campaign is underperforming. "Four systems, one answer, one click." |
| 5:00 | **AI Analyst** | Click *"Why are conversions dropping for Aurora in Northern Europe?"* → it writes SQL and briefs you. "Anyone in merchandising can ask this." |
| 6:00 | **Performance Proof** | Show measured p50/p95. Click **Run live probe**. "This is real, and you can rerun it." |
| 6:45 | Close | "Governed, serverless, fast, Databricks + Real-Time Lakehouse for retail serving." |

---

## ⏱️ 20-minute flow (full walkthrough)

1. **Executive Overview** (2 min), KPIs, trends, alert summary, recommended action.
2. **Brand & Region Drill-down** (2 min), change Brand/Region/Channel filters live;
   emphasize instant, governed slicing on the same tables.
3. **Real-Time Pulse** (2 min), anomaly cards, urgency ranking, full feed.
4. **Hyperpersonalization** (3 min), segment funnel, the **propensity matrix**, and
   the key idea: **stock-aware offers**, we never target an out-of-stock SKU.
5. **Product & Inventory** (3 min), walk the four tabs; land on low-stock
   high-demand and margin-at-risk; connect to the storyline.
6. **Fulfillment & Logistics** (2 min), the regional disruption; pressure gauge;
   node detail.
7. **Campaigns** (2 min), the underperforming campaign, conversion by audience.
8. **Scenario** (2 min), the one-click root-cause diagnosis (the centerpiece).
9. **AI Analyst** (2 min), a couple of prebuilt questions + one freeform.
10. **Performance Proof + Architecture** (2 min), measured numbers, then flip to
    `docs/ARCHITECTURE.md` / the pipeline notebook for the technical buyer.

---

## Measured performance (this deployment, 2026-07-29)

Same governed gold tables (~945K-row `g_sales_enriched`), same 13-query suite,
two warehouses, **measured**, not claimed:

| Warehouse | Engine | Weighted p50 | Weighted p95 | Cold start |
|-----------|--------|--------------|--------------|------------|
| Serverless Starter | Standard DBSQL | 665 ms | 815 ms | 1291 ms |
| **Real-Time Warehouse (Small)** | **Real-Time Lakehouse** | **166 ms** | **171 ms** | 411 ms |

**Headline: Real-Time Lakehouse is ~4× faster than standard DBSQL** on the identical
workload (166 ms vs 665 ms p50), with a strikingly flat p95 (171 ms), the
low-latency serving story. Rerun live:
`python scripts/benchmark.py --compare`.

## Key talking points

- **One governed copy.** Unity Catalog managed tables; the app reads only curated
  **gold serving tables** (`g_*`), data prep is fully separated from serving.
- **Serverless-first & read-optimized.** Liquid clustering + OPTIMIZE + statistics
  on the gold layer; the app issues cheap, selective reads via the
  databricks-sql-connector, the **Real-Time Lakehouse** path.
- **Stock-aware everything.** Personalization and recommendations respect
  available-to-promise, so activation never drives demand to empty shelves.
- **AI that stays governed.** The copilot is SELECT-only and schema-grounded; it
  runs on the **Databricks Foundation Model API** (no external service), with a
  deterministic fallback so it never dead-ends on stage.
- **Honest performance.** Every "measured" number comes from a repeatable harness;
  nothing is fabricated.

---

## Executive voiceover (sample, ~45s)

> *"Every day, this business generates millions of signals, a sold-out size in
> Madrid, a surge on a new jacket in Berlin, a campaign quietly underperforming, a
> distribution center falling behind. Individually they're noise. Together, in one
> governed place, they're a decision. This is that place. In the last fifteen
> minutes, demand for our Aurora outerwear spiked in Northern Europe, and at the
> same moment, our highest-velocity sizes went to stock-out risk in Iberia. The
> command center didn't just show us; it told us why conversion was slipping and
> what to do about it, rebalance stock, pause the campaign that's wasting spend,
> retarget our loyal customers with what we can actually ship. All on one governed,
> serverless platform, fast enough to matter. That's Databricks and Real-Time Lakehouse
> for retail."*

---

## Likely objections & answers

| Objection | Answer |
|-----------|--------|
| *"Is this real-time or micro-batch?"* | The serving layer is read-optimized gold; freshness is a function of how often you rebuild/append gold (here, on demand). The pattern extends to streaming ingestion + incremental gold, same serving path. |
| *"Won't concurrency crush the warehouse?"* | Serverless SQL autoscales; the gold tables are pre-aggregated and clustered so each read is cheap. See the concurrency test in `docs/BENCHMARKING.md`, rerun it live. |
| *"How is this governed?"* | Everything is Unity Catalog managed tables with tags; the copilot is SELECT-only and schema-grounded; no external data services. |
| *"Is the AI making up SQL?"* | It's schema-grounded and validated (SELECT-only, forced LIMIT, gold tables only). You can inspect every generated query in the UI. |
| *"Is this our real data?"* | No, it's realistic **synthetic** data inspired by Nimbus Group-style operations, generated locally. Nothing copyrighted or private. Swap in your own gold tables and the app works unchanged. |
| *"What does it cost to run?"* | Serverless SQL bills per-use; the read-optimized gold layer keeps scans small. The benchmark's throughput/QPS gives a concrete sizing anchor. |
