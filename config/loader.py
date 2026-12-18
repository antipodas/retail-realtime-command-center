"""Central config loader shared by every component of the demo.

Reads config/demo.yaml once and exposes a typed-ish accessor. Kept dependency-
light (only PyYAML) so it works both locally and inside a Databricks App.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

# Repo root = parent of the config/ directory.
_CONFIG_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CONFIG_DIR.parent
_CONFIG_PATH = _CONFIG_DIR / "demo.yaml"


def discover_warehouses(db: dict[str, Any]) -> dict[str, str]:
    """Pick warehouse ids by role from the workspace.

    serving  -> the first REALTIME (real-time) warehouse, read-optimized, used by the app
    prep     -> the standard serverless warehouse (name hint first), used for writes
    Reads the raw REST payload, so it does not depend on the installed SDK version.
    Returns {} if the SDK or the workspace is not reachable, so offline runs still work.
    """
    try:
        from databricks.sdk import WorkspaceClient
        from databricks.sdk.core import Config

        if os.getenv("DATABRICKS_HOST"):
            w = WorkspaceClient()
        else:
            w = WorkspaceClient(config=Config(profile=db["profile"]))
        whs = w.api_client.do("GET", "/api/2.0/sql/warehouses").get("warehouses", [])
    except Exception:  # noqa: BLE001
        return {}

    def wtype(x: dict) -> str:
        return str(x.get("warehouse_type") or "").upper()

    serving = next((x["id"] for x in whs if wtype(x) == "REALTIME"), None)
    hint = (db.get("warehouse_name_hint") or "").lower()
    standard = [x for x in whs if wtype(x) != "REALTIME"]
    prep = (next((x["id"] for x in standard if hint and hint in x.get("name", "").lower()), None)
            or next((x["id"] for x in standard if x.get("enable_serverless_compute")), None)
            or next((x["id"] for x in standard), None))
    return {"serving": serving or prep, "prep": prep}


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    """Load and cache the demo configuration.

    Environment overrides (useful inside a deployed Databricks App where the
    app.yaml injects env vars, or locally to target another profile):
      - RT_CATALOG, RT_SCHEMA, RT_PROFILE, RT_HOST, RT_WAREHOUSE_ID (serving),
        RT_PREP_WAREHOUSE_ID (prep)
      - DATABRICKS_WAREHOUSE_ID / DATABRICKS_PREP_WAREHOUSE_ID (set by the App resources)

    Any warehouse id left empty in the config is discovered by role (see
    discover_warehouses), so every consumer sees concrete ids.
    """
    with open(_CONFIG_PATH, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    db = cfg["databricks"]
    db["catalog"] = os.getenv("RT_CATALOG", db["catalog"])
    db["schema"] = os.getenv("RT_SCHEMA", db["schema"])
    db["profile"] = os.getenv("RT_PROFILE", db["profile"])
    db["host"] = os.getenv("RT_HOST", db.get("host") or None)
    for env_name, key in (("RT_WAREHOUSE_ID", "warehouse_id"),
                          ("DATABRICKS_WAREHOUSE_ID", "warehouse_id"),
                          ("RT_PREP_WAREHOUSE_ID", "prep_warehouse_id"),
                          ("DATABRICKS_PREP_WAREHOUSE_ID", "prep_warehouse_id")):
        if os.getenv(env_name):
            db[key] = os.getenv(env_name)

    warehouses = cfg.get("warehouses", [])
    needs = (not db.get("warehouse_id") or not db.get("prep_warehouse_id")
             or any(not w.get("id") for w in warehouses))
    if needs:
        found = discover_warehouses(db)
        db["warehouse_id"] = db.get("warehouse_id") or found.get("serving") or ""
        db["prep_warehouse_id"] = db.get("prep_warehouse_id") or found.get("prep") or db["warehouse_id"]
        by_role = {"serving": db["warehouse_id"], "baseline": db["prep_warehouse_id"]}
        for w in warehouses:
            if not w.get("id"):
                w["id"] = by_role.get(w.get("role"), "")
    return cfg


def repo_root() -> Path:
    return _REPO_ROOT


def fqn(table: str, cfg: dict[str, Any] | None = None) -> str:
    """Fully-qualified `catalog.schema.table` name."""
    cfg = cfg or load()
    db = cfg["databricks"]
    return f"{db['catalog']}.{db['schema']}.{table}"


def scale_profile(cfg: dict[str, Any] | None = None, name: str | None = None) -> dict[str, Any]:
    cfg = cfg or load()
    name = name or cfg["default_scale"]
    return cfg["scales"][name]


if __name__ == "__main__":  # quick sanity check: python -m config.loader
    import json

    c = load()
    print(json.dumps({"catalog": c["databricks"]["catalog"],
                      "schema": c["databricks"]["schema"],
                      "profile": c["databricks"]["profile"],
                      "scales": list(c["scales"].keys())}, indent=2))
