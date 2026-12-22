"""Shared helpers for the scripts layer: SDK client bound to profile `demo`,
config access, and pretty console output.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.loader import load  # noqa: E402

try:
    from rich.console import Console
    _console = Console()

    def info(msg: str) -> None:
        _console.print(f"[cyan]›[/cyan] {msg}")

    def ok(msg: str) -> None:
        _console.print(f"[green]✓[/green] {msg}")

    def warn(msg: str) -> None:
        _console.print(f"[yellow]![/yellow] {msg}")

    def err(msg: str) -> None:
        _console.print(f"[red]✗[/red] {msg}")

    def rule(title: str) -> None:
        _console.rule(f"[bold]{title}")
except Exception:  # rich optional
    def info(msg: str) -> None: print(f"› {msg}")
    def ok(msg: str) -> None: print(f"✓ {msg}")
    def warn(msg: str) -> None: print(f"! {msg}")
    def err(msg: str) -> None: print(f"✗ {msg}")
    def rule(title: str) -> None: print(f"\n==== {title} ====")


def sdk_client():
    """WorkspaceClient bound to the demo profile (demo)."""
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.core import Config

    cfg = load()
    profile = cfg["databricks"]["profile"]
    return WorkspaceClient(config=Config(profile=profile)), profile


def cfg_db() -> dict:
    return load()["databricks"]


def resolve_warehouse(w=None) -> str:
    """Warehouse for WRITES (DDL, COPY INTO, CTAS, OPTIMIZE, UPDATE): the standard
    serverless prep warehouse. Real-Time Lakehouse warehouses reject writes.
    The config pin wins; otherwise it is discovered by role in config/loader.py."""
    db = cfg_db()
    wid = db.get("prep_warehouse_id") or db.get("warehouse_id")
    if not wid:
        raise RuntimeError(
            "No standard serverless SQL warehouse found. Create one or set "
            "databricks.prep_warehouse_id in config/demo.yaml.")
    return wid


def warehouse_auto_stop_mins(w, wid: str) -> int | None:
    """auto_stop_mins of a warehouse (0 means it never stops when idle). Read from the raw
    REST payload so it does not depend on the installed SDK's enum values. None if unknown."""
    try:
        return int(w.api_client.do("GET", f"/api/2.0/sql/warehouses/{wid}").get("auto_stop_mins") or 0)
    except Exception:  # noqa: BLE001
        return None


def resolve_serving_warehouse(w=None) -> str:
    """Warehouse the app reads from: the REALTIME serving warehouse (config pin, else
    discovered). Falls back to the prep warehouse, with a warning, if none exists."""
    db = cfg_db()
    if db.get("warehouse_id"):
        return db["warehouse_id"]
    warn("No REALTIME warehouse found, serving from the standard warehouse instead.")
    return resolve_warehouse(w)
