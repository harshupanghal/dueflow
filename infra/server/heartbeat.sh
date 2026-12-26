#!/usr/bin/env bash
# Every five minutes: does the site answer at its public address, and how full is the disk? If the
# server is down nothing is sent, and the alarm treats silence as down.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
. ./lib.sh
up=0
curl -fsS --max-time 20 -o /dev/null "https://$(setting DOMAIN)/health" && up=1
metric SiteUp "$up"
metric DiskUsedPercent "$(df --output=pcent / | tail -1 | tr -dc 0-9)"
