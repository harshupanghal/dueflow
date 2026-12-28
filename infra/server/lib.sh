# shellcheck shell=bash
# Shared by the scripts beside it; each one sources it from its own folder.
# server.conf is written when the server is created (infra/terraform/server.tf).
export PATH="$PATH:/usr/local/bin"
DUEFLOW_HOME="${DUEFLOW_HOME:-/opt/dueflow}"
# shellcheck source=/dev/null
. "$DUEFLOW_HOME/server.conf" # AWS_REGION, PARAMETER_PATH, BACKUP_BUCKET
export AWS_REGION DUEFLOW_HOME

compose() { docker compose --env-file .env --env-file release.env "$@"; }

setting() { sed -n "s/^$1='\(.*\)'\$/\1/p" .env; }

# One number for the alarms in infra/terraform/alarms.tf.
metric() { aws cloudwatch put-metric-data --namespace DueFlow --metric-name "$1" --value "$2"; }
