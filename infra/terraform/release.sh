#!/bin/sh
# The start of a release on the server (release.tf gives this to Systems Manager, which fills in the
# image). The rest is in the image itself: infra/server/deploy.sh.
set -eu
image='{{ image }}'
cloud-init status --wait >/dev/null || true
echo "Fetching the image"
docker pull --quiet "$image" >/dev/null
release="/opt/dueflow/releases/$(echo "${image##*:}" | cut -c1-12)"
mkdir -p "$release"
box="$(docker create "$image")"
docker cp --quiet "$box:/app/infra/server/." "$release"
docker rm "$box" >/dev/null
touch "$release"
exec bash "$release/deploy.sh" "$image"
