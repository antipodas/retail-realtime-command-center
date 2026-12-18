#!/usr/bin/env python3
"""Roll the synthetic estate's clock forward so the demo shows data TODAY.

The generator anchors every timestamp to generation time (see data_gen/generate.py
`anchor = datetime.now(...)`). The app, by contrast, queries relative to
`current_date()` with 7-14 day windows (app/lib/queries.py). Once the data is more
than ~7 days old, every executive query returns zero rows and the app looks empty
even though the tables are full.

This script shifts every BRONZE timestamp forward by
`datediff(current_date(), max(event_ts::date))` days so the newest row lands on
today, then re-runs the gold build so the derived g_* tables pick up the new dates.

Writes run on the PREP (DBSQL) warehouse, Real-Time Lakehouse rejects UPDATE/CTAS.
Run:  python scripts/refresh_dates.py            (default profile from config)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts._common import cfg_db, err, info, ok, sdk_client, warn  # noqa: E402

# Bronze table -> timestamp columns to shift. Gold tables are DERIVED from these
# and rebuilt afterwards, so we never shift g_* directly.
BRONZE_TS_COLS = {
    "sales_facts": ["event_ts"],
    "customer_behavior_events": ["event_ts"],
    "inventory_snapshot": ["snapshot_ts"],
    "fulfillment_signals": ["snapshot_ts"],
    "campaign_events": ["launch_ts"],
}


def run(w, wid: str, sql: str, wait: str = "50s"):
    from databricks.sdk.service.sql import Disposition, Format

    resp = w.statement_execution.execute_statement(
        warehouse_id=wid, statement=sql, wait_timeout=wait,
        disposition=Disposition.INLINE, format=Format.JSON_ARRAY)
    while resp.status and resp.status.state.value in ("PENDING", "RUNNING"):
        time.sleep(0.5)
        resp = w.statement_execution.get_statement(resp.statement_id)
    if resp.status and resp.status.state.value != "SUCCEEDED":
        msg = resp.status.error.message if resp.status.error else resp.status.state.value
        raise RuntimeError(f"SQL failed: {msg}\n---\n{sql[:400]}")
    return resp.result.data_array if (resp.result and resp.result.data_array) else []


def refresh_dates(w=None, profile: str | None = None) -> int:
    """Shift bronze timestamps so the newest row is TODAY, then rebuild gold.

    Returns the number of days shifted (0 = data already current). Safe to call
    repeatedly and from the deploy flow, it no-ops when nothing is stale.
    Reuses an existing WorkspaceClient if passed (avoids re-auth in deploy)."""
    db = cfg_db()
    catalog, schema = db["catalog"], db["schema"]
    c = f"{catalog}.{schema}"
    prep_wid = db.get("prep_warehouse_id") or db["warehouse_id"]

    if w is None:
        w, profile = sdk_client()
    info(f"profile={profile}  prep_warehouse={prep_wid}  target={c}")

    # 1) Compute the shift from the freshest bronze fact table.
    rows = run(w, prep_wid,
               f"SELECT datediff(current_date(), CAST(MAX(event_ts) AS DATE)) "
               f"FROM {c}.sales_facts")
    shift = int(rows[0][0]) if rows and rows[0][0] is not None else 0
    if shift <= 0:
        ok(f"Data already current (shift={shift}). Nothing to do.")
        return 0
    info(f"Shifting all bronze timestamps forward by {shift} days.")

    # 2) Shift each bronze table's timestamp columns (prep/DBSQL, RT rejects writes).
    for table, cols in BRONZE_TS_COLS.items():
        sets = ", ".join(f"{col} = {col} + INTERVAL {shift} DAYS" for col in cols)
        info(f"UPDATE {table} ({', '.join(cols)}) += {shift}d")
        run(w, prep_wid, f"UPDATE {c}.{table} SET {sets}")
    ok("Bronze timestamps shifted.")

    # 3) Re-run the gold build so g_* tables re-derive dates from the shifted bronze.
    gold_sql = (Path(__file__).resolve().parent.parent / "sql" / "03_gold_serving.sql").read_text()
    gold_sql = gold_sql.replace("${catalog}", catalog).replace("${schema}", schema)
    stmts = [s.strip() for s in
             "\n".join(l for l in gold_sql.splitlines() if not l.strip().startswith("--")).split(";")
             if s.strip()]
    info(f"Rebuilding {len(stmts)} gold statements on prep warehouse…")
    for i, s in enumerate(stmts, 1):
        first = s.splitlines()[0][:70]
        info(f"  [{i}/{len(stmts)}] {first}")
        run(w, prep_wid, s, wait="50s")
    ok("Gold rebuilt.")

    # 4) Verify.
    v = run(w, prep_wid,
            f"SELECT CAST(MAX(event_date) AS STRING), current_date(), "
            f"SUM(CASE WHEN event_date >= current_date() - INTERVAL 7 DAYS THEN 1 ELSE 0 END) "
            f"FROM {c}.g_exec_kpis_hourly")
    if v:
        mx, today, last7 = v[0]
        ok(f"g_exec_kpis_hourly max={mx} today={today} rows_in_last_7d={last7}")
    return shift


def main() -> int:
    refresh_dates()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
