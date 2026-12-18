#!/usr/bin/env python3
"""End-to-end validation for the deployed demo (profile: RT_PROFILE, default demo).

Runs the validation SQL, checks connectivity, verifies gold tables exist and are
non-empty, and confirms the storyline events are present. Exits non-zero on any
hard failure so it can gate CI / the run script.

Usage:
    python scripts/validate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.lib.db import healthcheck, run_query, schema_prefix  # noqa: E402
from scripts._common import err, ok, rule, warn  # noqa: E402

GOLD_TABLES = [
    "g_sales_enriched", "g_exec_kpis_hourly", "g_conversion_funnel",
    "g_inventory_health", "g_fulfillment_pressure", "g_campaign_performance",
    "g_realtime_pulse", "g_location_dim",
]

STORYLINE_CHECKS = [
    ("demand_spike_last_15m",
     "SELECT COUNT(*) FROM {c}.g_sales_enriched WHERE event_ts >= "
     "(SELECT max(event_ts) FROM {c}.g_sales_enriched) - INTERVAL 15 MINUTES", 100),
    ("stockout_risk_present",
     "SELECT COUNT(*) FROM {c}.g_inventory_health WHERE stock_risk_flag='stockout_risk'", 1),
    ("underperforming_campaign",
     "SELECT COUNT(*) FROM {c}.g_campaign_performance WHERE performance_flag='underperforming'", 1),
]


def main() -> int:
    rule("Connectivity")
    hc = healthcheck()
    if not hc.get("ok"):
        err(f"Not reachable: {hc.get('error')}")
        warn("Run: databricks auth login --profile <your profile>")
        return 2
    ok(f"connected (source={hc['source']}, probe {hc['latency_s']}s)")

    c = schema_prefix()
    failures = 0

    rule("Gold serving tables")
    for t in GOLD_TABLES:
        try:
            _, rows, dt = run_query(f"SELECT COUNT(*) FROM {c}.{t}")
            n = rows[0][0]
            if n and n > 0:
                ok(f"{t:<26} {n:>12,} rows  ({dt*1000:.0f}ms)")
            else:
                err(f"{t}: empty")
                failures += 1
        except Exception as e:  # noqa: BLE001
            err(f"{t}: {e}")
            failures += 1

    rule("Storyline integrity")
    for name, sql, threshold in STORYLINE_CHECKS:
        try:
            _, rows, _ = run_query(sql.format(c=c))
            n = rows[0][0]
            if n >= threshold:
                ok(f"{name:<26} {n} (>= {threshold})")
            else:
                err(f"{name}: {n} < {threshold}")
                failures += 1
        except Exception as e:  # noqa: BLE001
            err(f"{name}: {e}")
            failures += 1

    rule("Result")
    if failures:
        err(f"{failures} check(s) failed.")
        return 1
    ok("All validation checks passed. Demo is ready. 🎉")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
