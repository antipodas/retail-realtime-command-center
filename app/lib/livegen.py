"""Live micro-event generator for the demo's LIVE mode.

Injects a small burst of fresh sales rows into g_sales_enriched, concentrated on
the storyline spike (Nimbus/AURORA Outerwear in Northern Europe, timestamped now), 
so the Executive Overview KPIs and the Real-Time Pulse visibly move while the
audience watches. Writes go through the PREP (DBSQL) warehouse (RT is read-only).

Best-effort: never raises into the UI.
"""
from __future__ import annotations

import random

from config.loader import load
from lib.db import _sdk, schema_prefix


def _prep_wh() -> str:
    import os
    db = load()["databricks"]
    return (os.getenv("DATABRICKS_PREP_WAREHOUSE_ID")
            or db.get("prep_warehouse_id") or db["warehouse_id"])


def live_tick(n: int = 12) -> dict:
    """Insert `n` fresh spike sales rows (now) into g_sales_enriched. Returns
    {ok, rows, revenue, error}."""
    try:
        cfg = load()
        s = cfg["storyline"]
        prefix = schema_prefix()
        brand = s.get("spike_brand", "AURORA")
        region = s.get("spike_region", "Northern Europe")
        category = s.get("spike_category", "Outerwear")

        # Pick real spike SKUs to keep referential coherence.
        _, skus, _ = _run(f"SELECT sku_id, list_price, gross_margin_pct FROM "
                          f"{prefix}.product_catalog WHERE brand='{brand}' "
                          f"AND category='{category}' LIMIT 40")
        if not skus:
            _, skus, _ = _run(f"SELECT sku_id, list_price, gross_margin_pct FROM "
                              f"{prefix}.product_catalog WHERE brand='{brand}' LIMIT 40")
        if not skus:
            return {"ok": False, "rows": 0, "revenue": 0.0, "error": "no spike SKUs"}

        # A representative Northern Europe location.
        _, locs, _ = _run(f"SELECT location_id FROM {prefix}.g_location_dim "
                          f"WHERE region='{region}' LIMIT 20")
        loc_ids = [r[0] for r in locs] or ["WEB-EU"]

        rows_sql = []
        total_rev = 0.0
        for _ in range(n):
            sku, price, gm = random.choice(skus)
            price = float(price or 49.0)
            gm = float(gm or 0.5)
            units = random.choice([1, 1, 2, 3])
            rev = round(price * units, 2)
            gp = round(rev * gm, 2)
            total_rev += rev
            loc = random.choice(loc_ids)
            ch = random.choice(["store", "digital"])
            rows_sql.append(
                f"(current_timestamp(), CAST(current_timestamp() AS DATE), "
                f"date_trunc('HOUR', current_timestamp()), '{sku}', '{brand}', "
                f"'{category}', NULL, NULL, NULL, NULL, '{loc}', '{ch}', "
                f"'{region}', NULL, NULL, NULL, NULL, {units}, {price}, 0.0, "
                f"{rev}, {gp}, 0.05, false, {round(gm,4)})")

        cols = ("event_ts, event_date, event_hour, sku_id, brand, category, "
                "subcategory, season, margin_band, lifecycle_status, location_id, "
                "channel_type, region, country, city, format, cluster, units, "
                "unit_list_price, discount_pct, revenue, gross_profit, returns_risk, "
                "promotion_flag, realized_margin_pct")
        sql = f"INSERT INTO {prefix}.g_sales_enriched ({cols}) VALUES " + ", ".join(rows_sql)
        _sdk().statement_execution.execute_statement(
            warehouse_id=_prep_wh(), statement=sql, wait_timeout="30s")
        return {"ok": True, "rows": n, "revenue": round(total_rev, 2), "error": None}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "rows": 0, "revenue": 0.0, "error": str(e)}


def reset_live() -> dict:
    """Remove ALL rows injected by live_tick(), returning the estate to its
    pre-LIVE baseline. Live rows are marked by NULL subcategory+season (organic
    gold rows always have those populated). Returns {ok, removed, error}."""
    try:
        prefix = schema_prefix()
        # Count first (for feedback), then delete.
        _, cnt, _ = _run(
            f"SELECT COUNT(*) FROM {prefix}.g_sales_enriched "
            f"WHERE subcategory IS NULL AND season IS NULL")
        removed = int(cnt[0][0]) if cnt else 0
        _sdk().statement_execution.execute_statement(
            warehouse_id=_prep_wh(),
            statement=f"DELETE FROM {prefix}.g_sales_enriched "
                      f"WHERE subcategory IS NULL AND season IS NULL",
            wait_timeout="30s")
        return {"ok": True, "removed": removed, "error": None}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "removed": 0, "error": str(e)}


def _run(sql: str):
    from lib.db import run_query
    return run_query(sql)
