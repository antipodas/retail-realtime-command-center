#!/usr/bin/env python3
"""Find, stop or remove everything the Retail Command Center deploy creates.

Everything is matched by this demo's own names and config, never by role:

  app         bundle/resources/app.yml            (exact app name)
  job         bundle/resources/job_build.yml      (exact name, plus the demo tag)
  warehouse   databricks.warehouse_id pin, or the exact serving_warehouse_name
  schema      databricks.catalog . databricks.schema, with its tables and volume
  catalog     databricks.catalog (only with --drop-catalog, and only when empty)
  folder      the bundle root path in the user's workspace home

Never touched: the prep (standard serverless) warehouse, any other catalog, schema,
warehouse, job or app, and any workspace file that the bundle did not create.

Modes:
  --dry-run       Read-only. Lists what still exists and whether it bills while idle.
                  Exit 0 if nothing demo-owned is left to remove, 2 if something is.
  (default)       Shows the plan, asks you to type DELETE (or --yes), removes in
                  dependency order, then re-checks and exits 1 if anything is left.
  --stop-only     Stops the app and the serving warehouse. Keeps all data.
  --keep-data     Keeps the UC schema (tables, volume, run log).
  --drop-catalog  Also drops the catalog, only if it is empty afterwards.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from databricks.sdk.errors import NotFound  # noqa: E402

from scripts._common import cfg_db, err, info, ok, rule, sdk_client, warn  # noqa: E402

try:
    from rich.markup import escape as _esc
except Exception:  # rich is optional in _common
    def _esc(s: str) -> str:
        return s

ROOT = Path(__file__).resolve().parent.parent
TARGET = "demo"
WAIT = dt.timedelta(minutes=10)
WH_BILLING = {"RUNNING", "STARTING", "STOPPING"}
APP_OFF = {"STOPPED", "DELETING"}
# Files the bundle writes into its root folder. Anything else there is not ours to remove.
BUNDLE_LEFTOVERS = {".bundle", "files"}
NOT_OURS_SCHEMAS = {"information_schema", "default"}


@dataclass
class Item:
    kind: str            # app | job | warehouse | schema | table | volume | catalog | folder
    name: str            # what a person recognises
    ref: str             # what the API call needs: id, full name or path
    state: str = ""
    billing_now: bool = False
    idle: str = "no"     # the "bills while idle?" answer, with the reason
    stoppable: bool = False
    keep: str = ""       # non-empty: kept on purpose (reason). Not a leftover.


def _yaml(rel: str) -> dict:
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


def demo_names(me: str, db: dict) -> dict:
    """Names come from the bundle and config files, the single source of truth."""
    app = _yaml("bundle/resources/app.yml")["resources"]["apps"]["retail_command_center"]
    job = _yaml("bundle/resources/job_build.yml")["resources"]["jobs"]["retail_build"]
    raw = _yaml("config/demo.yaml")["databricks"]
    root = _yaml("databricks.yml")["targets"][TARGET]["workspace"]["root_path"]
    # SDK workspace paths omit the /Workspace prefix.
    root = root.replace("${workspace.current_user.userName}", me).removeprefix("/Workspace")
    return {
        "app": app["name"],
        "job": job["name"],
        "job_tag": job["tags"]["demo"],
        "warehouse_name": raw.get("serving_warehouse_name"),
        "warehouse_ids": {x for x in (raw.get("warehouse_id"), os.getenv("RT_WAREHOUSE_ID")) if x},
        "prep_ids": {x for x in (raw.get("prep_warehouse_id"), os.getenv("RT_PREP_WAREHOUSE_ID")) if x},
        "root": root,
        "catalog": db["catalog"],
        "schema": db["schema"],
    }


def _get(fn):
    """Return the object, or None when it does not exist. Other errors propagate, so a
    permission problem can never look like 'nothing is billing'."""
    try:
        return fn()
    except NotFound:
        return None


def inventory(w, n: dict, a: argparse.Namespace) -> tuple[list[Item], list[str]]:
    items: list[Item] = []
    notes: list[str] = []
    stop_only = a.stop_only

    def keep_data(kind: str) -> str:
        if stop_only:
            return "kept (--stop-only)"
        if a.keep_data and kind in ("schema", "table", "volume"):
            return "kept (--keep-data)"
        return ""

    app = _get(lambda: w.apps.get(n["app"]))
    if app is not None:
        st = app.compute_status.state.value if app.compute_status and app.compute_status.state else "UNKNOWN"
        billing = st not in APP_OFF
        items.append(Item("app", n["app"], n["app"], st, billing,
                          "YES, app compute runs whenever the app is up" if billing
                          else "no (stopped)", stoppable=True))

    for job in w.jobs.list(name=n["job"]):
        s = job.settings
        if s is None or s.name != n["job"]:
            continue
        if (s.tags or {}).get("demo") != n["job_tag"]:
            notes.append(f"job '{s.name}' exists with other tags: not touched")
            continue
        items.append(Item("job", s.name, str(job.job_id), idle="no (a job bills only during a run)",
                          keep="kept (--stop-only)" if stop_only else ""))

    for wh in w.api_client.do("GET", "/api/2.0/sql/warehouses").get("warehouses", []):
        wid, wname = wh.get("id", ""), wh.get("name", "")
        if wid in n["prep_ids"]:
            continue
        if not (wid in n["warehouse_ids"] or (n["warehouse_name"] and wname == n["warehouse_name"])):
            continue
        st = wh.get("state", "UNKNOWN")
        auto = int(wh.get("auto_stop_mins") or 0)
        billing = st in WH_BILLING
        idle = (f"yes while running, auto-stops after {auto} min idle" if auto
                else "YES, no auto-stop: bills until it is stopped")
        items.append(Item("warehouse", wname, wid, st, billing, idle, stoppable=True))

    schema_full = f"{n['catalog']}.{n['schema']}"
    if _get(lambda: w.schemas.get(schema_full)) is not None:
        items.append(Item("schema", schema_full, schema_full, idle="no (storage only)",
                          keep=keep_data("schema")))
        for t in w.tables.list(catalog_name=n["catalog"], schema_name=n["schema"]):
            items.append(Item("table", t.name, t.full_name or f"{schema_full}.{t.name}",
                              idle="no (storage only)", keep=keep_data("table")))
        for v in w.volumes.list(catalog_name=n["catalog"], schema_name=n["schema"]):
            items.append(Item("volume", v.name, v.full_name or f"{schema_full}.{v.name}",
                              idle="no (managed files, storage only)", keep=keep_data("volume")))

    if _get(lambda: w.catalogs.get(n["catalog"])) is not None:
        if stop_only:
            keep = "kept (--stop-only)"
        elif a.keep_data:
            keep = "kept; its schema stays with --keep-data"
        elif not a.drop_catalog:
            keep = "kept by default; --drop-catalog removes it when empty"
        else:
            keep = ""
        items.append(Item("catalog", n["catalog"], n["catalog"], idle="no (metadata only)", keep=keep))

    status = _get(lambda: w.workspace.get_status(n["root"]))
    if status is not None:
        kids = {o.path.rsplit("/", 1)[-1] for o in w.workspace.list(n["root"])}
        extra = sorted(kids - BUNDLE_LEFTOVERS)
        keep = "kept (--stop-only)" if stop_only else (
            f"not removed: holds {extra}, which the bundle did not create" if extra else "")
        items.append(Item("folder", n["root"], n["root"], idle="no (workspace files)", keep=keep))

    return items, notes


def print_items(items: list[Item], notes: list[str]) -> None:
    if not items:
        ok("No demo resources found.")
    width = max((len(i.name) for i in items), default=10)
    for it in items:
        tag = "[KEPT]   " if it.keep else ("[BILLING]" if it.billing_now else "[found]  ")
        state = it.state or "-"
        line = f"  {tag} {it.kind:<9} {it.name:<{width}}  state={state:<9} bills while idle: {it.idle}"
        if it.keep:
            line += f"  ({it.keep})"
        print(line)
    for note in notes:
        warn(_esc(note))


def plan(items: list[Item], stop_only: bool) -> None:
    for it in items:
        if it.keep:
            act = f"KEEP ({it.keep})"
        elif stop_only:
            act = "STOP" if it.billing_now else "nothing to stop (not billing)"
        elif it.stoppable and it.billing_now:
            act = "STOP, then DELETE"
        else:
            act = "DELETE"
        print(f"  {it.kind:<9} {it.name}  ->  {act}")


def bundle_destroy(profile: str) -> int:
    cmd = ["databricks", "bundle", "destroy", "--profile", profile, "-t", TARGET, "--auto-approve"]
    info("$ " + " ".join(cmd))
    try:
        return subprocess.call(cmd, cwd=ROOT)
    except FileNotFoundError:
        warn("databricks CLI not found on PATH; deleting the bundle objects directly instead.")
        return 127


def stop_item(w, it: Item) -> None:
    if it.kind == "app":
        w.apps.stop(it.ref).result(timeout=WAIT)
    elif it.kind == "warehouse":
        w.warehouses.stop(it.ref).result(timeout=WAIT)


def delete_item(w, it: Item) -> None:
    if it.kind == "app":
        w.apps.delete(it.ref)
    elif it.kind == "job":
        w.jobs.delete(int(it.ref))
    elif it.kind == "warehouse":
        w.warehouses.delete(it.ref)
    elif it.kind == "table":
        w.tables.delete(it.ref)
    elif it.kind == "volume":
        w.volumes.delete(it.ref)
    elif it.kind == "schema":
        w.schemas.delete(it.ref, force=True)
    elif it.kind == "catalog":
        w.catalogs.delete(it.ref, force=True)
    elif it.kind == "folder":
        w.workspace.delete(it.ref, recursive=True)


def step(results: list, label: str, fn) -> None:
    try:
        fn()
        results.append((label, "done"))
    except NotFound:
        results.append((label, "already gone"))
    except Exception as e:  # noqa: BLE001
        results.append((label, f"FAILED: {e}"))


def run_actions(w, items: list[Item], profile: str, stop_only: bool, results: list) -> None:
    live = [i for i in items if not i.keep]
    # 1. Stop the compute first, so a later failure cannot leave it running.
    for it in live:
        if it.stoppable and it.billing_now:
            step(results, f"stop {it.kind} {it.name}", lambda it=it: stop_item(w, it))
    if stop_only:
        return
    # 2. Bundle-managed objects (app, job, bundle files), then direct deletes by identity
    #    for anything the bundle step left behind.
    rc = bundle_destroy(profile)
    results.append(("bundle destroy (app, job, bundle files)",
                    "done" if rc == 0 else f"exit {rc}, direct deletes below cover what is left"))
    for kind in ("app", "job", "warehouse", "table", "volume", "schema"):
        for it in live:
            if it.kind == kind:
                step(results, f"delete {kind} {it.name}", lambda it=it: delete_item(w, it))
    for it in live:
        if it.kind == "catalog":
            try:
                others = [s.name for s in w.schemas.list(catalog_name=it.ref)
                          if s.name not in NOT_OURS_SCHEMAS]
            except NotFound:
                others = []
            if others:
                results.append((f"catalog {it.name}", f"kept, other schemas present: {others}"))
            else:
                step(results, f"delete catalog {it.name}", lambda it=it: delete_item(w, it))
    for it in live:
        if it.kind == "folder":
            step(results, f"delete workspace folder {it.name}", lambda it=it: delete_item(w, it))


def verify(items: list[Item], stop_only: bool, dry_run: bool, failed: bool) -> int:
    billing = [i for i in items if i.billing_now and not i.keep]
    left = [i for i in items if not i.keep]
    kept = [i for i in items if i.keep]
    if billing:
        err(_esc(f"Billing now: {', '.join(f'{i.kind} {i.name}' for i in billing)}"))
    else:
        ok("Billing now: no")
    if kept:
        print("  Kept on purpose: " + _esc(", ".join(f"{i.kind} {i.name}" for i in kept)))
    if dry_run:
        if left:
            warn(_esc(f"{len(left)} demo resource(s) still exist. Run without --dry-run to remove them."))
            return 2
        ok("Nothing demo-owned is left to remove.")
        return 0
    if stop_only:
        return 1 if billing else 0
    if failed:
        err("One or more steps failed: see Summary above.")
    if left:
        err(_esc(f"Still exists: {', '.join(f'{i.kind} {i.name}' for i in left)}"))
    if failed or left:
        return 1
    ok("Nothing left behind.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true",
                    help="read-only: list what still exists and what bills; change nothing")
    ap.add_argument("--yes", action="store_true", help="skip the DELETE confirmation")
    ap.add_argument("--stop-only", action="store_true",
                    help="stop the app and the serving warehouse; keep all data")
    ap.add_argument("--keep-data", action="store_true", help="keep the UC schema, tables and volume")
    ap.add_argument("--drop-catalog", action="store_true",
                    help="also drop the catalog, only if it is empty afterwards")
    a = ap.parse_args()
    if a.dry_run and (a.stop_only or a.yes):
        ap.error("--dry-run changes nothing: do not combine it with --stop-only or --yes")
    if a.stop_only and (a.keep_data or a.drop_catalog):
        ap.error("--stop-only already keeps all data")
    if a.keep_data and a.drop_catalog:
        ap.error("--drop-catalog needs the schema removed: do not combine it with --keep-data")

    try:
        w, profile = sdk_client()
        me = w.current_user.me().user_name
    except Exception as e:  # noqa: BLE001
        err(f"Auth failed: {e}")
        return 2

    names = demo_names(me, cfg_db())
    mode = "dry-run" if a.dry_run else ("stop-only" if a.stop_only else "teardown")
    rule(f"Demo resources in profile {profile} ({mode})")
    try:
        items, notes = inventory(w, names, a)
    except Exception as e:  # noqa: BLE001
        err(f"Could not read the workspace (nothing was changed): {e}")
        return 2
    print_items(items, notes)

    if a.dry_run:
        rule("Result")
        return verify(items, a.stop_only, True, failed=False)

    live = [i for i in items if not i.keep]
    if not live:
        rule("Result")
        return verify(items, a.stop_only, False, failed=False)

    rule("Plan")
    plan(items, a.stop_only)
    # Stop-only is reversible and deletes nothing, so it does not ask for DELETE.
    if not a.yes and not a.stop_only:
        try:
            ans = input("\nType DELETE to run this plan (anything else cancels): ")
        except EOFError:
            ans = ""
        if ans.strip() != "DELETE":
            warn("Cancelled. Nothing was changed.")
            return 1

    results: list = []
    rule("Run")
    run_actions(w, items, profile, a.stop_only, results)

    rule("Summary")
    for label, res in results:
        print(f"  {res:<46} {_esc(label)}")
    failed = any(res.startswith("FAILED") for _, res in results)

    rule("Verify: inventory after the run")
    try:
        after, notes2 = inventory(w, names, a)
    except Exception as e:  # noqa: BLE001
        err(f"Could not re-read the workspace to verify: {e}")
        return 1
    print_items(after, notes2)
    rule("Result")
    return verify(after, a.stop_only, False, failed=failed)


if __name__ == "__main__":
    raise SystemExit(main())
