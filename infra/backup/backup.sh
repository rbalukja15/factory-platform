#!/usr/bin/env bash
# Nightly encrypted backup of the database, copied off the server (M0-6).
#
# pg_dump | age (public key) -> a file on this server -> rclone to a remote. The server holds only the
# PUBLIC key, so whoever breaks into it cannot read the backups; the private key is kept
# elsewhere (see docs/operations.md). 30 daily and 12 monthly copies are kept.
#
# Run from infra/ by cron (see docs/operations.md). Settings, in the environment or infra/.env:
#   BACKUP_AGE_RECIPIENT   age public key ("age1...")                       required
#   BACKUP_REMOTE          rclone remote and folder, e.g. b2:factory-backups required
#   BACKUP_STAGE_DIR       where the newest copies stay on the server        /var/backups/factory
#   BACKUP_KEEP_DAILY      daily copies kept off the server                  30
#   BACKUP_KEEP_MONTHLY    monthly copies kept off the server                12
#   BACKUP_PING_URL        called after a good run (dead-man's-switch check)  unset
#   BACKUP_DUMP_CMD        command that writes the dump to stdout            docker compose exec -T db pg_dump ...
set -euo pipefail

# Read only our own settings from .env. It is a Compose file, not a shell script: other lines
# (passwords with $ or &) must not be run.
if [ -f .env ]; then
  for name in BACKUP_AGE_RECIPIENT BACKUP_REMOTE BACKUP_PING_URL BACKUP_STAGE_DIR \
    BACKUP_KEEP_DAILY BACKUP_KEEP_MONTHLY; do
    line="$(grep -m1 "^$name=" .env || true)"
    value="${line#*=}"
    value="${value%$'\r'}"            # a Windows line ending
    value="${value#[\"\']}"; value="${value%[\"\']}"  # one pair of quotes, which Compose allows
    if [ -z "${!name:-}" ] && [ -n "$line" ] && [ -n "$value" ]; then
      export "$name=$value"
    fi
  done
fi

: "${BACKUP_AGE_RECIPIENT:?set BACKUP_AGE_RECIPIENT (the age public key)}"
: "${BACKUP_REMOTE:?set BACKUP_REMOTE (an rclone remote and folder)}"
STAGE="${BACKUP_STAGE_DIR:-/var/backups/factory}"
KEEP_DAILY="${BACKUP_KEEP_DAILY:-30}"
KEEP_MONTHLY="${BACKUP_KEEP_MONTHLY:-12}"
# A typo in a retention number must not stop a backup: use the default and say so.
for name in KEEP_DAILY KEEP_MONTHLY; do
  if ! [[ "${!name}" =~ ^[0-9]+$ ]]; then
    echo "backup: BACKUP_$name is '${!name}', not a whole number; using the default" >&2
    [ "$name" = KEEP_DAILY ] && KEEP_DAILY=30 || KEEP_MONTHLY=12
  fi
done
DUMP_CMD="${BACKUP_DUMP_CMD:-docker compose exec -T db pg_dump -U factory -d factory --format=custom}"
RCLONE="${RCLONE:-rclone}"
NOW="${BACKUP_NOW:-$(date -u +%Y-%m-%d-%H%M%S)}"
MONTH="${NOW:0:7}"
REMOTE="${BACKUP_REMOTE%/}"

log() { echo "backup: $*" >&2; }

mkdir -p "$STAGE"
partial="$STAGE/.factory-$NOW.partial"
daily="factory-daily-$NOW.dump.age"
# On any failure: no half file, and an instant alert at services that take "<url>/fail"
# (healthchecks.io); others notice the missing ping instead.
cleanup() {
  local status=$?
  rm -f "$partial"
  if [ "$status" -ne 0 ] && [ -n "${BACKUP_PING_URL:-}" ]; then
    curl -fsS -m 10 -o /dev/null "${BACKUP_PING_URL%/}/fail" || true
  fi
}
trap cleanup EXIT

# One run at a time: a late run and the next night's must not prune and upload together.
exec 9>"$STAGE/.lock"
if ! flock -n 9; then
  log "another backup is still running"
  exit 1
fi

# pipefail: a failing pg_dump fails the whole pipe, and no half file is kept.
# An empty input still encrypts to a file with content, so check the dump itself: every
# pg_dump --format=custom starts with "PGDMP".
check_dump() {
  local magic
  magic="$(dd bs=1 count=5 2>/dev/null)"
  if [ "$magic" != "PGDMP" ]; then
    log "the dump is empty or not a pg_dump custom dump, giving up"
    return 1
  fi
  printf PGDMP
  cat
}
log "dumping"
# shellcheck disable=SC2086  # DUMP_CMD is a command line on purpose
$DUMP_CMD | check_dump | age -r "$BACKUP_AGE_RECIPIENT" >"$partial"
mv "$partial" "$STAGE/$daily"

log "copying $daily off the server"
"$RCLONE" copyto "$STAGE/$daily" "$REMOTE/daily/$daily"

# The first backup of each month is also kept as that month's copy. Only a listing that worked
# (or a folder that does not exist yet, rclone's exit 3) may say "none yet": after a network
# error we leave the month alone, and --immutable stops an upload ever replacing a copy.
monthly_failed=0
status=0
listing="$("$RCLONE" lsf "$REMOTE/monthly" 2>/dev/null)" || status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 3 ]; then
  log "could not list the monthly copies (rclone exit $status); not touching the month's copy"
elif ! grep -q "^factory-monthly-$MONTH" <<<"$listing"; then
  log "first backup of $MONTH: keeping it as the monthly copy"
  "$RCLONE" copyto --immutable "$STAGE/$daily" "$REMOTE/monthly/factory-monthly-$MONTH.dump.age" \
    || { log "could not write the monthly copy"; monthly_failed=1; }
fi

# Keep the newest N of each kind (names sort by date; 0 keeps everything, as GNU head -n -0). Errors here must not hide a good backup.
prune() { # folder keep
  local old
  old="$({ "$RCLONE" lsf "$REMOTE/$1" --files-only 2>/dev/null || true; } | sort | head -n "-$2")" || return 0
  for name in $old; do
    log "removing $1/$name"
    "$RCLONE" deletefile "$REMOTE/$1/$name" || log "could not remove $1/$name"
  done
}
prune daily "$KEEP_DAILY"
prune monthly "$KEEP_MONTHLY"

# On this server only the last three stay.
# shellcheck disable=SC2012
ls -1t "$STAGE"/factory-daily-*.dump.age 2>/dev/null | tail -n +4 | xargs -r rm -f --

# The daily copy is safe by now; but a monthly copy that cannot be written must not look like success.
if [ "$monthly_failed" -ne 0 ]; then
  log "the daily copy is safe, but the monthly copy failed"
  exit 1
fi

date -u +%FT%TZ >"$STAGE/last-success"
if [ -n "${BACKUP_PING_URL:-}" ]; then
  curl -fsS -m 10 --retry 3 -o /dev/null "$BACKUP_PING_URL" || log "could not reach the ping URL"
fi
log "done"
