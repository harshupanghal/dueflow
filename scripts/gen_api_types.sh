#!/usr/bin/env bash
# Regenerates docs/contracts/openapi.json from the backend, then frontend/src/api/schema.ts from it.
#   bash scripts/gen_api_types.sh           write both files
#   bash scripts/gen_api_types.sh --check   fail when either file is out of date (stage 12 of verify.sh)
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/.."
python_bin="${PYTHON:-$root/backend/.venv/bin/python}"

if [ "${1:-}" = "--check" ]; then
  "$python_bin" "$here/export_openapi.py" --check
  tmp="$(mktemp "$root/frontend/.schema-check.XXXXXX.ts")"
  trap 'rm -f "$tmp"' EXIT
  (cd "$root/frontend" && npx --no-install openapi-typescript ../docs/contracts/openapi.json -o "$tmp" >/dev/null)
  if ! diff -q "$tmp" "$root/frontend/src/api/schema.ts" >/dev/null; then
    echo "frontend/src/api/schema.ts is out of date. Run: bash scripts/gen_api_types.sh" >&2
    exit 1
  fi
  echo "api types are up to date"
  exit 0
fi

"$python_bin" "$here/export_openapi.py"
mkdir -p "$root/frontend/src/api"
(cd "$root/frontend" && npx --no-install openapi-typescript ../docs/contracts/openapi.json -o src/api/schema.ts)
