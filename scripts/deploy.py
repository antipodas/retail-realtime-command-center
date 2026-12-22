#!/usr/bin/env python3
"""Deploy the Databricks Asset Bundle (job + notebook + app) to profile demo,
then run the SQL build job so the gold serving layer is ready.

Steps:
  1. Resolve the warehouse id (config pin or auto-select serverless).
  2. Render static job SQL into bundle/sql_job/.
  3. `databricks bundle deploy --profile demo -t demo --var warehouse_id=...`.
  4. `databricks bundle run retail_build --profile demo -t demo`.
  5. Print the deployed App URL.

Usage:
    python scripts/deploy.py                 # full deploy + build
    python scripts/deploy.py --no-run        # deploy only (skip job run)
    python scripts/deploy.py --app-only      # redeploy just the app
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _ensure_terraform_env() -> None:
    """Work around environments where `bundle deploy` can't download Terraform
    ("openpgp: key expired"). If a local terraform is on PATH, point the CLI at
    it and pin the version so it's accepted."""
    if os.getenv("DATABRICKS_TF_EXEC_PATH"):
        return
    tf = shutil.which("terraform")
    if not tf:
        return
    os.environ["DATABRICKS_TF_EXEC_PATH"] = tf
    try:
        out = subprocess.check_output([tf, "version", "-json"], text=True)
        import json as _json
        ver = _json.loads(out).get("terraform_version")
        if ver:
            os.environ.setdefault("DATABRICKS_TF_VERSION", ver)
    except Exception:
        pass

from scripts._common import (  # noqa: E402
    cfg_db,
    err,
    info,
    ok,
    resolve_serving_warehouse,
    resolve_warehouse,
    rule,
    sdk_client,
    warehouse_auto_stop_mins,
    warn,
)

ROOT = Path(__file__).resolve().parent.parent
TARGET = "demo"


def run(cmd: list[str]) -> int:
    info("$ " + " ".join(cmd))
    return subprocess.call(cmd, cwd=ROOT)


def _sync_app_config() -> None:
    """Keep the app self-contained: copy config/ and the measured benchmark
    summaries into app/ so the deployed app (which only ships app/'s contents)
    has them. Prevents drift from the toolchain."""
    src = ROOT / "config"
    dst = ROOT / "app" / "config"
    dst.mkdir(exist_ok=True)
    for name in ("demo.yaml", "loader.py", "__init__.py"):
        s = src / name
        if s.exists():
            shutil.copy2(s, dst / name)
    # Benchmark summaries → app/benchmarks/ (Performance Proof reads them).
    bsrc = ROOT / "benchmarks"
    bdst = ROOT / "app" / "benchmarks"
    bdst.mkdir(exist_ok=True)
    for name in ("latest_summary.json", "comparison_summary.json"):
        s = bsrc / name
        if s.exists():
            shutil.copy2(s, bdst / name)


def main() -> int:
    _ensure_terraform_env()
    _sync_app_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-run", action="store_true", help="Deploy but don't run the build job.")
    ap.add_argument("--app-only", action="store_true", help="Only (re)deploy the app.")
    ap.add_argument("--no-refresh", action="store_true",
                    help="Skip rolling the data clock forward to today after the build.")
    args = ap.parse_args()

    db = cfg_db()
    profile = db["profile"]

    rule("Resolve warehouses")
    try:
        w, _ = sdk_client()
        me = w.current_user.me()
        ok(f"authenticated as {me.user_name} (profile {profile})")
    except Exception as e:  # noqa: BLE001
        err(f"Auth failed: {e}")
        warn(f"Run:  databricks auth login --profile {profile}")
        return 2
    serving_wid = resolve_serving_warehouse(w)
    prep_wid = resolve_warehouse(w)
    ok(f"serving (REALTIME) warehouse_id={serving_wid}")
    ok(f"prep (standard serverless) warehouse_id={prep_wid}")
    # Cost guard: the serving warehouse must stop when idle. README step 2 sets 10 minutes.
    auto_stop = warehouse_auto_stop_mins(w, serving_wid)
    if auto_stop is not None and (auto_stop == 0 or auto_stop > 10):
        warn(f"serving warehouse auto_stop_mins={auto_stop or 'off'}: it bills while idle. "
             "Set auto_stop_mins to 10 (README step 2) or stop it with scripts/teardown.sh --stop-only.")

    rule("Render job SQL")
    if run([sys.executable, "scripts/render_job_sql.py"]):
        err("render failed"); return 1

    var = ["--var", f"warehouse_id={serving_wid}", "--var", f"prep_warehouse_id={prep_wid}"]

    rule("Validate bundle")
    if run(["databricks", "bundle", "validate", "--profile", profile, "-t", TARGET,
            *var]):
        err("bundle validate failed"); return 1

    rule("Deploy bundle")
    if run(["databricks", "bundle", "deploy", "--profile", profile, "-t", TARGET,
            *var]):
        err("bundle deploy failed"); return 1
    ok("bundle deployed")

    if not args.app_only and not args.no_run:
        rule("Run build job (bronze → gold → optimize)")
        if run(["databricks", "bundle", "run", "retail_build",
                "--profile", profile, "-t", TARGET, *var]):
            err("build job failed"); return 1
        ok("serving layer built")

        # Read-path validation on the REALTIME serving warehouse (Jobs cannot run SQL
        # tasks on it, so this runs here). sql/05_validate.sql only reads.
        rule("Validate the read path on the serving warehouse")
        if run([sys.executable, "scripts/run_sql.py", "sql/05_validate.sql", "--print",
                "--warehouse-id", serving_wid]):
            err("validation failed on the serving warehouse"); return 1
        ok("validation passed on the serving warehouse")

        # The generator anchors data to build time, but the app queries the last
        # 7-14 days relative to current_date(). Roll the clock forward so the
        # newest row is TODAY, keeping the app populated for the demo.
        if not args.no_refresh:
            rule("Refresh data clock (shift dates to today)")
            try:
                from scripts.refresh_dates import refresh_dates
                refresh_dates(w=w, profile=profile)
            except Exception as e:  # noqa: BLE001
                err(f"date refresh failed: {e}")
                return 1

    rule("App")
    info("Start or redeploy the app (the bundle deploy only creates it):")
    if run(["databricks", "bundle", "run", "retail_command_center",
            "--profile", profile, "-t", TARGET, *var]):
        err("app start failed; run it by hand with the command above"); return 1
    info(f"App status: databricks apps get retail-command-center --profile {profile}")

    ok("Deploy complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
