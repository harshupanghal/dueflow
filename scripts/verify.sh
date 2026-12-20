#!/usr/bin/env bash
# The single definition of "the build is good" (NFR9.2). CI calls this same script.
#
#   bash scripts/verify.sh               run the 15 stages in order, stop at the first failure
#   bash scripts/verify.sh --volume      also run the full-volume test and write docs/quality/u1-volume-run.txt
#   bash scripts/verify.sh --self-test   check that a missing Docker is reported clearly, then exit
#
# Stages: 1 prerequisites, 2 test database, 3 backend install, 4 secret scan, 5 ruff, 6 mypy strict,
# 7 migrations up-down-up, 8 backend tests (80% overall), 9 per-module 100% floor, 10 dependency audit,
# 11 frontend install, 12 API contract and types, 13 frontend lint/format/type-check, 14 frontend tests,
# 15 frontend build. The test database is started in stage 2 and always stopped when the script exits.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$here/.." && pwd)"
backend="$root/backend"
frontend="$root/frontend"
generator="$root/data/fixtures/packs/tools"
compose=(docker compose -f "$root/infra/docker-compose.test.yml")
docker_bin="${DUEFLOW_DOCKER_BIN:-docker}"
run_volume=0
self_test=0
db_started=0
current_stage="(none)"

for arg in "$@"; do
  case "$arg" in
    --volume) run_volume=1 ;;
    --self-test) self_test=1 ;;
    *) echo "verify: unknown option $arg" >&2; exit 2 ;;
  esac
done

fail() {
  echo "" >&2
  echo "verify: FAILED at stage ${current_stage}: $1" >&2
  exit 1
}

stage() {
  current_stage="$1 $2"
  echo ""
  echo "=== Stage $1: $2 ==="
}

cleanup() {
  if [ "$db_started" = 1 ]; then
    "${compose[@]}" down >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

stage_prerequisites() {
  stage 1 "Prerequisites"
  command -v "$docker_bin" >/dev/null 2>&1 || fail "Docker is not installed or not on PATH (needed for the test database)"
  "$docker_bin" info >/dev/null 2>&1 || fail "Docker is installed but its daemon is not running"
  command -v node >/dev/null 2>&1 || fail "Node 20 or newer is not installed"
  node_major="$(node -p 'process.versions.node.split(".")[0]')"
  [ "$node_major" -ge 20 ] || fail "Node 20 or newer is required, found $(node -v)"
  if ! command -v uv >/dev/null 2>&1 && ! command -v python3.12 >/dev/null 2>&1; then
    fail "Python 3.12 is not installed (install it, or install uv, which can fetch it)"
  fi
}

if [ "$self_test" = 1 ]; then
  DUEFLOW_DOCKER_BIN="/nonexistent/docker-for-self-test"
  docker_bin="$DUEFLOW_DOCKER_BIN"
  if output="$( (stage_prerequisites) 2>&1)"; then
    echo "verify self-test: FAILED, a missing Docker was not detected" >&2
    exit 1
  fi
  case "$output" in
    *"Docker is not installed"*) echo "verify self-test: PASSED, missing Docker is reported clearly" ;;
    *) echo "verify self-test: FAILED, the message did not name Docker: $output" >&2; exit 1 ;;
  esac
  exit 0
fi

# Throwaway settings for this run: nothing here is a real secret and nothing leaves the machine.
export DATABASE_URL="postgresql+psycopg://dueflow:dueflow-test-only@127.0.0.1:5433/dueflow_test"
export ENVIRONMENT="local"
export SESSION_SECRET="verify-run-$(date +%s)-not-a-real-secret"
export FILE_KEY_CURRENT="k1"
export FILE_KEY_k1="$(head -c 32 /dev/urandom | base64)"
export APP_ORIGIN="http://localhost:5173"
export DOCUMENT_ROOT="$backend/.data/verify-documents"
export MAILBOX_ROOT="$backend/.mailbox/verify"
unset AI_API_KEY || true

stage_prerequisites

stage 2 "Test database"
"${compose[@]}" up -d --wait --wait-timeout 30 >/dev/null 2>&1 || fail "the test database did not become healthy within 30 seconds"
db_started=1

stage 3 "Backend install"
if [ ! -x "$backend/.venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 "$backend/.venv" >/dev/null || fail "could not create the backend virtual environment"
  else
    python3.12 -m venv "$backend/.venv" || fail "could not create the backend virtual environment"
  fi
fi
py="$backend/.venv/bin/python"
if command -v uv >/dev/null 2>&1; then
  tmp_lock="$(mktemp "$backend/.lock-check.XXXXXX")"
  # start from the committed pins: this catches pyproject drift, not every new upstream release
  cp "$backend/requirements.lock" "$tmp_lock"
  uv pip compile "$backend/pyproject.toml" --extra dev --extra fixtures --python 3.12 -o "$tmp_lock" >/dev/null 2>&1 || { rm -f "$tmp_lock"; fail "could not resolve the backend dependencies"; }
  # comment lines name the output path and are ignored; every pinned package and version is compared
  if ! diff -q <(grep -v '^ *#' "$tmp_lock") <(grep -v '^ *#' "$backend/requirements.lock") >/dev/null; then
    rm -f "$tmp_lock"
    fail "backend/requirements.lock is out of date; run: uv pip compile backend/pyproject.toml --extra dev --extra fixtures --python 3.12 -o backend/requirements.lock"
  fi
  rm -f "$tmp_lock"
  uv pip sync --python "$py" "$backend/requirements.lock" >/dev/null || fail "installing the backend lock file failed"
  uv pip install --python "$py" --no-deps -e "$backend" >/dev/null || fail "installing the backend package failed"
else
  "$py" -m pip install --quiet -r "$backend/requirements.lock" || fail "installing the backend lock file failed"
  "$py" -m pip install --quiet --no-deps -e "$backend" || fail "installing the backend package failed"
fi

stage 4 "Secret scan"
"$py" "$here/secret_scan.py" || fail "a secret-like string was found (or the baseline is out of date)"

stage "4b" "Structure check and its tests"
# new and modified files must follow the structure rules; existing debt is baselined in scripts/structure-baseline.json
(cd "$root" && "$py" scripts/structure_check.py) || fail "a new structure-rule violation was found (see scripts/structure_check.py output)"
(cd "$root" && "$py" -m pytest -q --no-cov -p no:cacheprovider scripts/tests factory/tests) || fail "the structure-check or factory-guard tests failed"

stage 5 "Backend lint and format"
# the golden-set generator (U14) lives outside backend/ and is checked with the same settings
(cd "$backend" && "$py" -m ruff check --config pyproject.toml . "$generator" && "$py" -m ruff format --config pyproject.toml --check . "$generator") || fail "ruff reported findings"

stage 6 "Backend type-check"
(cd "$backend" && "$py" -m mypy . "$generator") || fail "mypy --strict reported errors"

stage 7 "Migrations"
(
  cd "$backend"
  "$py" -m alembic upgrade head && "$py" -m alembic downgrade base && "$py" -m alembic upgrade head
) || fail "a migration failed (up, down or up again)"

stage 8 "Backend tests and 80% overall coverage"
(
  cd "$backend"
  "$py" -m pytest tests/u1 tests/fixtures_packs tests/evals -q --cov=app --cov=fixture_checks --cov=evals --cov-branch --cov-report= --cov-fail-under=80 -m "not volume"
) || fail "a backend test failed or coverage is under 80%"

stage 9 "Per-module 100% coverage floor"
PYTHON="$py" bash "$here/coverage_floor.sh" || fail "a money, date or approval module is under 100% line and branch coverage"

stage 10 "Dependency audit (backend)"
(cd "$backend" && "$py" "$here/pip_audit_gate.py") || fail "pip-audit found a vulnerability with a fix available"

stage 11 "Frontend install"
(cd "$frontend" && npm ci --no-audit --no-fund >/dev/null) || fail "npm ci failed"
stage "10b" "Dependency audit (frontend)"
(cd "$frontend" && npm audit --omit=dev --audit-level=high) || fail "npm audit found a high severity vulnerability"

stage 12 "API contract and types"
PYTHON="$py" bash "$here/gen_api_types.sh" --check || fail "the committed OpenAPI file or generated types differ from the backend"

stage 13 "Frontend lint, format and type-check"
(cd "$frontend" && npm run --silent lint && npm run --silent format:check && npm run --silent typecheck) || fail "eslint, prettier or tsc reported findings"

stage 14 "Frontend tests"
(cd "$frontend" && npx vitest run src) || fail "a frontend test failed"

stage 15 "Frontend build"
(cd "$frontend" && npx vite build >/dev/null) || fail "vite build failed"

if [ "$run_volume" = 1 ]; then
  stage "V" "Full volume run (NFR5.5)"
  out="$root/docs/quality/u1-volume-run.txt"
  mkdir -p "$root/docs/quality"
  (cd "$backend" && "$py" -m pytest tests/u1/e2e -q --no-cov -m volume --durations=10) | tee "$out" || fail "the volume run failed"
  echo "verify: volume timings written to docs/quality/u1-volume-run.txt"
fi

echo ""
echo "verify: all stages passed"
