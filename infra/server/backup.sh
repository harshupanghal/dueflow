#!/usr/bin/env bash
# One backup of the database and of the app's folder, to S3. Documents are in their own bucket, which
# keeps deleted ones for 14 days; restore.sh brings them back. Runs every night (21:00 UTC, 02:30 in
# India) and before every release. S3 deletes backups after 14 days (infra/terraform/backups.tf).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./lib.sh
umask 077
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
name="$(date -u +%Y%m%dT%H%M%SZ)"

# Neither step needs the app, so a release that repairs a broken app can still back up first.
compose up -d --wait db >/dev/null 2>&1
compose exec -T db pg_dump -U dueflow -Fc dueflow >"$work/database.dump"
docker run --rm -v dueflow_files:/data:ro postgres:16 tar -C /data -czf - . >"$work/files.tgz"

aws s3 cp --only-show-errors "$work/files.tgz" "s3://$BACKUP_BUCKET/$name/files.tgz"
aws s3 cp --only-show-errors "$work/database.dump" "s3://$BACKUP_BUCKET/$name/database.dump"
metric BackupDone 1
echo "Backup $name saved."
