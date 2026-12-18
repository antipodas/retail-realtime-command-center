#!/usr/bin/env bash
# Tear down the demo: destroy the bundle (app + job) and optionally drop the UC
# schema. Profile: $RT_PROFILE (default demo). Prompts before the destructive UC drop.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d ".venv" ] && source .venv/bin/activate || true

PROFILE="${RT_PROFILE:-demo}"
TARGET="demo"
CATALOG_SCHEMA="$(python3 -c 'import yaml; d=yaml.safe_load(open("config/demo.yaml"))["databricks"]; print(d["catalog"] + "." + d["schema"])')"

echo "▸ Destroying bundle resources (app + job) for profile ${PROFILE}..."
databricks bundle destroy --profile "${PROFILE}" -t "${TARGET}" --auto-approve || true

read -r -p "Also DROP the Unity Catalog schema ${CATALOG_SCHEMA} and its data? [y/N] " ans
if [[ "${ans:-N}" =~ ^[Yy]$ ]]; then
  python scripts/run_sql.py sql/99_teardown.sql
  echo "✓ Schema dropped."
else
  echo "▸ Left UC data in place."
fi
echo "✓ Teardown complete."
