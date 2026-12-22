#!/usr/bin/env bash
# Tear down the demo: find, stop or remove what the deploy created. Profile: $RT_PROFILE (default demo).
# Flags go to scripts/teardown.py: --dry-run, --yes, --stop-only, --keep-data, --drop-catalog.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d ".venv" ] && source .venv/bin/activate || true
# No __pycache__ writes: --dry-run must leave the checkout untouched.
export PYTHONDONTWRITEBYTECODE=1
exec python3 scripts/teardown.py "$@"
