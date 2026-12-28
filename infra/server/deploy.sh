#!/usr/bin/env bash
# Puts one image live, from inside its own release folder:  bash deploy.sh <image>
# Backs up first, waits until the new version answers, and goes back to the previous one if it does
# not. AWS Systems Manager runs it (infra/terraform/release.tf); its output is public in GitHub, so
# it names no setting and prints no application log.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./lib.sh
. ./documents.sh
image="${1:?which image?}"
release="$(pwd -P)"
previous="$(readlink -e "$DUEFLOW_HOME/current" || true)"

exec 9>"$DUEFLOW_HOME/deploy.lock"
flock -n 9 || { echo "Another release is running."; exit 1; }

umask 077
aws ssm get-parameters-by-path --path "$PARAMETER_PATH" --with-decryption --output json |
  python3 write_env.py >.env.new
mv .env.new .env
printf "APP_IMAGE='%s'\nSKIP_MIGRATIONS=''\n" "$image" >release.env

compose pull --quiet web db >/dev/null 2>&1 || echo "Could not look for newer web server and database images; going on."
if [ -n "$previous" ]; then
  echo "Backing up before the change"
  bash "$previous/backup.sh"
fi

# While the old version still runs, so that every document is there when the new one starts.
if ! { bash files-access.sh && copy_documents; } 2>/dev/null; then
  echo "The documents bucket cannot be reached. Nothing was changed."
  exit 1
fi

start() { compose up -d --remove-orphans --wait --wait-timeout "${START_TIMEOUT:-180}" >/dev/null 2>&1; }

echo "Starting the new version"
if ! { start && compose exec -T app python -m app.documents.open_store >/dev/null 2>&1; }; then
  echo "The new version did not become healthy, or cannot keep documents."
  if [ -n "$previous" ] && [ "$previous" != "$release" ]; then
    # The database may already have the new version's tables, which the old one does not know: it
    # must start without trying to migrate.
    cd "$previous"
    sed -i "s/^SKIP_MIGRATIONS=.*/SKIP_MIGRATIONS='1'/" release.env
    if start; then
      echo "The previous version is live again."
    else
      echo "The previous version did not start either: see docs/deploy-aws.md, \"When a release fails\"."
    fi
  fi
  exit 1
fi

ln -sfn "$release" "$DUEFLOW_HOME/current"
cat >"${CRON_FILE:-/etc/cron.d/dueflow}" <<CRON
SHELL=/bin/bash
*/5 * * * * root bash $DUEFLOW_HOME/current/heartbeat.sh 2>&1 | logger -t dueflow
*/5 * * * * root bash $DUEFLOW_HOME/current/files-access.sh 2>&1 | logger -t dueflow
0 21 * * * root bash $DUEFLOW_HOME/current/backup.sh 2>&1 | logger -t dueflow
CRON
chmod 644 "${CRON_FILE:-/etc/cron.d/dueflow}"

# What the old version stored in its last moments goes along, and the folder is emptied: a document
# deleted in the app must not live on there.
move_documents 2>/dev/null || echo "Some documents are still in the server's folder; release again to move them."

# Keep the last three release folders, and drop DueFlow's own images (no others) once they are
# unused and older than two weeks.
find "$DUEFLOW_HOME/releases" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -rn | cut -d' ' -f2- |
  tail -n +4 | { grep -vxF -e "$release" -e "${previous:-none}" || true; } | xargs -r rm -r --
docker image prune -af --filter label=app=dueflow --filter until=336h >/dev/null
echo "The new version is live."
