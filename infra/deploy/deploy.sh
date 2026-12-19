#!/usr/bin/env bash
# Run on the server by the deploy job (M0-5), or by hand to roll back:
#
#   ./deploy/deploy.sh <full git sha> <image prefix, e.g. ghcr.io/owner>
#
# Points infra/.env at that commit's images, pulls them, restarts what changed, and checks that
# /api/health reports the new commit. Rolling back is the same command with an older sha. The
# images must exist (every deploy builds them; they are kept in the registry).
#
# Migrations run on every `up` and only go forward: rolling back code does not undo a migration,
# so roll back only across releases whose migrations are compatible (see infra/README.md).
set -euo pipefail

die() { echo "deploy: $*" >&2; exit 1; }
log() { echo "deploy: $*" >&2; }

cd "$(dirname "$0")/.."   # infra/
sha="${1:-}"
prefix="${2:-}"
[[ "$sha" =~ ^[0-9a-f]{40}$ ]] || die "usage: $0 <40-character git sha> <image prefix>"
[[ "$prefix" =~ ^[a-z0-9][a-z0-9./_-]*$ ]] || die "the image prefix is lower case, e.g. ghcr.io/owner"
[ -f .env ] || die "infra/.env is missing: see infra/README.md"
short="${sha:0:7}"

# Replace NAME=value in .env, or add it. awk, not sed: the value may hold characters sed reads.
set_env() {
  local tmp
  tmp="$(mktemp)"
  awk -v n="$1" -v v="$2" 'BEGIN { FS = OFS = "=" } $1 == n { print n "=" v; found = 1; next } { print } END { if (!found) print n "=" v }' .env >"$tmp"
  cat "$tmp" >.env   # keeps the file's owner and mode
  rm -f "$tmp"
}

# What runs now, to put back if the new version does not come up.
prev_backend="$(grep -m1 '^BACKEND_IMAGE=' .env | cut -d= -f2- || true)"
prev_web="$(grep -m1 '^WEB_IMAGE=' .env | cut -d= -f2- || true)"
prev_sha="$(grep -m1 '^GIT_SHA=' .env | cut -d= -f2- || true)"
# A fresh .env holds the dev names (factory-backend:local): not a release to go back to.
case "$prev_backend" in */factory-backend:*) ;; *) prev_backend="" ;; esac
case "$prev_web" in */factory-web:*) ;; *) prev_web="" ;; esac
# From here on, any failure (pull, a migration that fails, the health check) puts the old names
# back, so a restart by hand never brings the failed version back. Containers are left as they are.
touched=0
finished=0
restore_env() {
  local status=$?
  if [ "$status" -ne 0 ] && [ "$touched" -eq 1 ] && [ "$finished" -eq 0 ]; then
    if [ -n "$prev_backend" ] && [ -n "$prev_web" ]; then
      set_env BACKEND_IMAGE "$prev_backend"
      set_env WEB_IMAGE "$prev_web"
      [ -n "$prev_sha" ] && set_env GIT_SHA "$prev_sha"
      log "failed. .env names the previous version again; to run it: ./deploy/deploy.sh ${prev_backend##*:} $prefix"
    else
      log "failed. This was the first deploy: there is no earlier version to go back to"
    fi
  fi
}
trap restore_env EXIT
touched=1
set_env BACKEND_IMAGE "$prefix/factory-backend:$sha"
set_env WEB_IMAGE "$prefix/factory-web:$sha"
set_env GIT_SHA "$short"

log "pulling the images for $short"
docker compose pull --quiet
log "starting"
docker compose up -d --remove-orphans

# The long-running services: all must be running, and healthy where they have a health check.
SERVICES="api web worker beat caddy db redis"
all_up() {
  local states svc
  # {{.Health}} is empty for a service without a health check, which leaves a trailing space.
  states="$(docker compose ps --format '{{.Service}} {{.State}} {{.Health}}' 2>/dev/null | sed 's/[[:space:]]*$//')" || return 1
  for svc in $SERVICES; do
    grep -Eq "^$svc running( healthy)?$" <<<"$states" || return 1
  done
}

health() {
  docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/api/health', timeout=4).read().decode())" 2>/dev/null
}
waited=0
until out="$(health)" && grep -Eq "\"status\": ?\"ok\"" <<<"$out" && grep -Eq "\"sha\": ?\"$short\"" <<<"$out" && all_up; do
  waited=$((waited + 5))
  if [ "$waited" -gt "${DEPLOY_HEALTH_TIMEOUT:-180}" ]; then
    log "the app did not report commit $short, a working database and every service up in time"
    [ -n "${out:-}" ] && log "last answer: $out"
    docker compose ps >&2 || true
    exit 1
  fi
  sleep 5
done

finished=1
echo "$(date -u +%FT%TZ) $sha" >>.deploy-history
log "deployed $short: $out"
# Old images pile up (two per release). Keep this release and the one before it, remove the
# app's other images (a rollback further back pulls them again from the registry). Only
# factory-backend and factory-web: nothing else on the server is touched.
keep_tag="${prev_backend##*:}"   # empty on a first deploy: keeps only the new release
for image in factory-backend factory-web; do
  for tag in $(docker images "$prefix/$image" --format '{{.Tag}}' 2>/dev/null); do
    if [ "$tag" != "$sha" ] && [ "$tag" != "$keep_tag" ]; then
      docker rmi "$prefix/$image:$tag" >/dev/null 2>&1 || true
    fi
  done
done
