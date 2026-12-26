#!/usr/bin/env bash
# Entrypoint of the production image (Dockerfile): migrate, then run the API and the worker
# together in one container, same pattern as scripts/demo.sh. The platform's restart policy is the
# supervisor: if either process exits, this script exits too (`wait -n`), and the container restarts.
set -euo pipefail
cd /app/backend

# Set only when a failed release goes back to the version before it (infra/server/deploy.sh): the
# database may be ahead of this version, which Alembic refuses.
[ -n "${SKIP_MIGRATIONS:-}" ] || python -m alembic upgrade head

trap 'kill 0' EXIT
python -m uvicorn app.main:app_factory --factory --host 0.0.0.0 --port "${PORT:-8000}" &
python -m app.worker &
wait -n
exit $?
