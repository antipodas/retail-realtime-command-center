#!/usr/bin/env bash
# Tear down the demo: destroy the bundle (app + job) and optionally drop the UC
# schema. Profile demo. Prompts before the destructive UC drop.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d ".venv" ] && source .venv/bin/activate || true

PROFILE="demo"
TARGET="demo"

echo "▸ Destroying bundle resources (app + job) for profile ${PROFILE}..."
databricks bundle destroy --profile "${PROFILE}" -t "${TARGET}" --auto-approve || true

read -r -p "Also DROP the Unity Catalog schema retail_demo.nimbus and its data? [y/N] " ans
if [[ "${ans:-N}" =~ ^[Yy]$ ]]; then
  python scripts/run_sql.py sql/99_teardown.sql
  echo "✓ Schema dropped."
else
  echo "▸ Left UC data in place."
fi
echo "✓ Teardown complete."
