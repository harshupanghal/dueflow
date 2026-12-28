# shellcheck shell=bash
# Documents between the server's folder, where they were until 2026-12-28, and the bucket. Sourced
# after lib.sh by deploy.sh and restore.sh. Without a bucket in the settings nothing happens.

_documents() { # sync or mv
  local bucket folder
  bucket="$(setting DOCUMENT_BUCKET)"
  folder="$(docker volume inspect -f '{{.Mountpoint}}' dueflow_files 2>/dev/null || true)/documents"
  [ -n "$bucket" ] && [ -d "$folder" ] || return 0
  aws s3 "$@" --only-show-errors --exclude '*' --include '*/*.bin' "$folder" "s3://$bucket"
}

copy_documents() { _documents sync; }

# Each file leaves the folder only after S3 has it.
move_documents() { _documents mv --recursive; }

bring_back_documents() { # backup name: documents deleted after that backup was made
  local bucket deleted key version
  bucket="$(setting DOCUMENT_BUCKET)"
  [ -n "$bucket" ] || return 0
  deleted="$(aws s3api list-object-versions --bucket "$bucket" --output json | python3 deleted_since.py "$1")"
  while read -r key version; do
    [ -n "$key" ] || continue
    aws s3api copy-object --bucket "$bucket" --key "$key" --copy-source "$bucket/$key?versionId=$version" </dev/null >/dev/null
  done <<<"$deleted"
}
