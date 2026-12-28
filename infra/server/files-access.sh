#!/usr/bin/env bash
# Gives the app's container one hour of access to the documents bucket and nothing else, every five
# minutes: the container cannot use the server's own role (infra/terraform/documents.tf).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./lib.sh
role="$(setting DOCUMENT_ROLE_ARN)"
[ -n "$role" ] || exit 0 # no bucket yet: documents are still in the folder
umask 077
folder="$DUEFLOW_HOME/files-access"
new="$folder/.new.$$"
unreachable=1
trap 'rm -f "$new"; metric DocumentsUnreachable "$unreachable"' EXIT

install -d -m 755 "$folder"
# shellcheck disable=SC2016 # the backticks are for aws, which reads `1` as a number
aws sts assume-role --role-arn "$role" --role-session-name app --duration-seconds 3600 --output json \
  --query 'Credentials.{Version: `1`, AccessKeyId: AccessKeyId, SecretAccessKey: SecretAccessKey, SessionToken: SessionToken, Expiration: Expiration}' >"$new"
chmod 400 "$new"
chown "${APP_USER:-10001}" "$new" # the user in the Dockerfile
mv -f "$new" "$folder/credentials.json"
unreachable=0
