#!/usr/bin/env bash
# Runs DueFlow locally for a demo: database on 5433, API on 8000, worker, web app on 5173.
# Uses the throwaway test database and keys; only the AI settings are read from backend/.env (never its database URL).
# Data lasts until the database is stopped or the test suite runs. Ctrl-C stops everything.
set -euo pipefail
cd "$(dirname "$0")/.."

env_value() { [ -f backend/.env ] && grep "^$1=" backend/.env | tail -1 | cut -d= -f2- || true; }

docker compose -f infra/docker-compose.test.yml up -d --wait
password="$(sed -n 's/.*POSTGRES_PASSWORD: //p' infra/docker-compose.test.yml)"
mkdir -p backend/.data
[ -f backend/.data/demo-keys ] || (umask 077; printf 'SESSION_SECRET=%s\nFILE_KEY_k1=%s\n' \
  "$(head -c 24 /dev/urandom | base64)" "$(head -c 32 /dev/urandom | base64)" > backend/.data/demo-keys)
set -a; . backend/.data/demo-keys; set +a
export DATABASE_URL="postgresql+psycopg://dueflow:${password}@127.0.0.1:5433/dueflow_test"
export ENVIRONMENT=local FILE_KEY_CURRENT=k1 APP_ORIGIN=http://localhost:5173
export DOCUMENT_ROOT="$PWD/backend/.data/documents" MAILBOX_ROOT="$PWD/backend/.mailbox"
AI_API_KEY="${AI_API_KEY:-$(env_value AI_API_KEY)}"; export AI_API_KEY
provider="${AI_PROVIDER:-$(env_value AI_PROVIDER)}"
model="${AI_MODEL:-$(env_value AI_MODEL)}"
if [ -z "$provider" ] && [ "${AI_API_KEY#sk-ant-}" = "$AI_API_KEY" ] && [ "$AI_API_KEY" = "$(env_value GEMINI_API_KEY)" ]; then
  provider=gemini
fi
[ "$provider" != gemini ] || model="${model:-$(env_value GEMINI_MODEL)}"
[ -z "$provider" ] || export AI_PROVIDER="$provider"
[ -z "$model" ] || export AI_MODEL="$model"
echo "Reading documents with: ${AI_PROVIDER:-anthropic} ${AI_MODEL:-(default model)}"

trap 'kill 0' EXIT
(cd backend && .venv/bin/python -m alembic upgrade head)
(cd backend && exec .venv/bin/python -m uvicorn app.main:app_factory --factory --port 8000) &
(cd backend && exec .venv/bin/python -m app.worker) &
(cd frontend && exec npm run dev) &
wait
