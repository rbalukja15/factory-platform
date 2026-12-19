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

previous="$(grep -m1 '^BACKEND_IMAGE=' .env | cut -d= -f2- || true)"
set_env BACKEND_IMAGE "$prefix/factory-backend:$sha"
set_env WEB_IMAGE "$prefix/factory-web:$sha"
set_env GIT_SHA "$short"

log "pulling the images for $short"
docker compose pull --quiet
log "starting"
docker compose up -d --remove-orphans

health() {
  docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/api/health', timeout=4).read().decode())" 2>/dev/null
}
waited=0
until out="$(health)" && grep -Eq "\"status\": ?\"ok\"" <<<"$out" && grep -Eq "\"sha\": ?\"$short\"" <<<"$out"; do
  waited=$((waited + 5))
  if [ "$waited" -gt "${DEPLOY_HEALTH_TIMEOUT:-180}" ]; then
    log "the app did not report commit $short and a working database in time"
    [ -n "${out:-}" ] && log "last answer: $out"
    if [ -n "$previous" ]; then
      log "to go back: ./deploy/deploy.sh ${previous##*:} $prefix"
    fi
    exit 1
  fi
  sleep 5
done

echo "$(date -u +%FT%TZ) $sha" >>.deploy-history
log "deployed $short: $out"
