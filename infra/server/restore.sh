#!/usr/bin/env bash
# Puts a backup back, replacing everything there now:  sudo bash /opt/dueflow/current/restore.sh <name>
# Without a name it lists the backups. The documents need the FILE_KEY_* they were stored with.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./lib.sh
. ./documents.sh
name="${1:-}"
[ -n "$name" ] || { aws s3 ls "s3://$BACKUP_BUCKET/"; exit 0; }
umask 077
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
aws s3 cp --only-show-errors "s3://$BACKUP_BUCKET/$name/database.dump" "$work/database.dump"
aws s3 cp --only-show-errors "s3://$BACKUP_BUCKET/$name/files.tgz" "$work/files.tgz"
gzip -t "$work/files.tgz"

read -rp "This replaces all current data with $name. Type restore to go on: " answer
[ "$answer" = restore ] || { echo "Nothing was changed."; exit 1; }
echo "Saving what is there now"
bash backup.sh
compose stop web app
# The whole schema goes first: a backup from an older version does not know newer tables.
{
  echo 'set client_min_messages = warning; drop schema public cascade; create schema public;'
  compose exec -T db pg_restore -f - <"$work/database.dump"
} | compose exec -T db psql -U dueflow -d dueflow -q --single-transaction -v ON_ERROR_STOP=1 >/dev/null
docker run --rm -i -v dueflow_files:/data postgres:16 \
  sh -c 'find /data -mindepth 1 -delete && tar -C /data -xzf -' <"$work/files.tgz"
bash files-access.sh
bring_back_documents "$name"
move_documents
sed -i "s/^SKIP_MIGRATIONS=.*/SKIP_MIGRATIONS=''/" release.env
if ! compose up -d --wait >/dev/null 2>&1; then
  # A backup made after a failed release is ahead of the version that runs now: see deploy.sh.
  sed -i "s/^SKIP_MIGRATIONS=.*/SKIP_MIGRATIONS='1'/" release.env
  compose up -d --wait >/dev/null 2>&1 || { echo "Restored $name, but the app does not start: read its log."; exit 1; }
fi
echo "Restored $name."
