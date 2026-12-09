#!/usr/bin/env bash
# Per-module coverage floor (NFR7.3): the modules in backend/coverage-floor-modules.txt must have
# 100% line and branch coverage in the data saved by the last pytest run (stage 8 of verify.sh).
# Run from the workspace root or from backend/:  bash ../scripts/coverage_floor.sh
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
backend="${FLOOR_BACKEND_DIR:-$here/../backend}"
python_bin="${PYTHON:-$backend/.venv/bin/python}"
list="$backend/coverage-floor-modules.txt"

modules="$(grep -v '^[[:space:]]*#' "$list" | grep -v '^[[:space:]]*$' | paste -sd, -)"
if [ -z "$modules" ]; then
  echo "coverage-floor: $list lists no modules" >&2
  exit 2
fi

cd "$backend"
"$python_bin" -m coverage report --include="$modules" --fail-under=100 --show-missing
