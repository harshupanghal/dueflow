#!/usr/bin/env bash
# Runs DueFlow locally for a demo: database on 5434, API on 8000, worker, web app on 5173.
# Uses its own local database and keys; only the AI and SMTP settings are read from backend/.env (never its database URL).
# Data is kept in the demo database volume; tests use a different database. Ctrl-C stops the app.
set -euo pipefail
cd "$(dirname "$0")/.."

env_value() { [ -f backend/.env ] && grep "^$1=" backend/.env | tail -1 | cut -d= -f2- || true; }

docker compose -f infra/docker-compose.demo.yml up -d --wait
password="$(sed -n 's/.*POSTGRES_PASSWORD: *\([^ ]*\).*/\1/p' infra/docker-compose.demo.yml)"
mkdir -p backend/.data
[ -f backend/.data/demo-keys ] || (umask 077; printf 'SESSION_SECRET=%s\nFILE_KEY_k1=%s\n' \
  "$(head -c 24 /dev/urandom | base64)" "$(head -c 32 /dev/urandom | base64)" > backend/.data/demo-keys)
set -a; . backend/.data/demo-keys; set +a
export DATABASE_URL="postgresql+psycopg://dueflow:${password}@127.0.0.1:5434/dueflow_demo"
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
for name in SMTP_HOST SMTP_PORT SMTP_USER SMTP_PASSWORD SMTP_FROM GOOGLE_CLIENT_ID VITE_GOOGLE_API_KEY ZOHO_CLIENT_ID ZOHO_CLIENT_SECRET; do
  value="${!name:-$(env_value "$name")}"
  [ -z "$value" ] || export "$name=$value"
done
# Google sign-in: the web app needs the same client ID as the API, so one setting serves both.
if [ -n "${GOOGLE_CLIENT_ID:-}" ]; then
  export VITE_GOOGLE_CLIENT_ID="${VITE_GOOGLE_CLIENT_ID:-$GOOGLE_CLIENT_ID}"
  echo "Google sign-in: on"
else
  echo "Google sign-in: off (set GOOGLE_CLIENT_ID in backend/.env to turn it on)"
fi
if [ -n "${SMTP_HOST:-}" ]; then echo "Email: REAL, sent through SMTP ($SMTP_HOST) to any address"; else echo "Email: written to $MAILBOX_ROOT"; fi
echo "Reading documents with: ${AI_PROVIDER:-anthropic} ${AI_MODEL:-(default model)}"

trap 'kill 0' EXIT
(cd backend && .venv/bin/python -m alembic upgrade head)
(cd backend && exec .venv/bin/python -m uvicorn app.main:app_factory --factory --port 8000) &
(cd backend && exec .venv/bin/python -m app.worker) &
(cd frontend && exec npm run dev) &
wait
