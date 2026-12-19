#!/usr/bin/env bash
# Tests for backup.sh and restore.sh. Needs age and rclone; the "off-server" remote is a folder.
#   infra/backup/test.sh
# With BACKUP_TEST_PG_URL=postgres://user:pass@host/db (a server you may create databases on) it
# also does a real pg_dump, restore and comparison.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fails=0

# backup.sh reads infra/.env from the folder it runs in: run in an empty one, with none of the
# settings a real server has, so a test run can never ping a real monitor.
cd "$work" || exit 1
unset BACKUP_PING_URL BACKUP_KEEP_DAILY BACKUP_KEEP_MONTHLY RCLONE

age-keygen -o "$work/key.txt" 2>/dev/null
recipient="$(age-keygen -y "$work/key.txt")"
export BACKUP_AGE_RECIPIENT="$recipient" BACKUP_REMOTE="$work/remote" BACKUP_STAGE_DIR="$work/stage"
export BACKUP_DUMP_CMD="printf PGDMP-fake-dump-of-%s ${BACKUP_TEST_MARK:-x}"

check() { # description, command...
  local what="$1"; shift
  if "$@" >/dev/null 2>&1; then echo "ok   $what"; else echo "FAIL $what"; fails=$((fails + 1)); fi
}
count() { find "$work/remote/$1" -type f 2>/dev/null | wc -l | tr -d ' '; }
run_at() { BACKUP_NOW="$1" "$here/backup.sh" >/dev/null 2>&1; }

# 1. A backup is encrypted, lands in daily/ and monthly/, and decrypts to the dump.
run_at 2027-01-05-020000
check "daily copy exists" test "$(count daily)" = 1
check "monthly copy exists" test -f "$work/remote/monthly/factory-monthly-2027-01.dump.age"
check "the file is not plain text" bash -c "! grep -q PGDMP '$work/remote/daily/factory-daily-2027-01-05-020000.dump.age'"
check "it decrypts to the dump" test "$(age -d -i "$work/key.txt" "$work/remote/daily/factory-daily-2027-01-05-020000.dump.age")" = "PGDMP-fake-dump-of-x"
check "last-success is written" test -s "$work/stage/last-success"

# 2. A second run in the same month adds a daily copy, not a monthly one.
run_at 2027-01-06-020000
check "two daily copies" test "$(count daily)" = 2
check "still one monthly copy" test "$(count monthly)" = 1

# 3. Retention: 30 daily and 12 monthly.
for m in 02 03 04 05 06 07 08 09 10 11 12; do run_at "2027-$m-01-020000"; done
run_at 2028-01-01-020000
run_at 2028-02-01-020000
check "monthly copies are capped at 12" test "$(count monthly)" = 12
check "the oldest month is gone" test ! -e "$work/remote/monthly/factory-monthly-2027-01.dump.age"
for d in $(seq 1 40); do run_at "$(printf '2028-03-%02d-020000' $((d % 28 + 1)))-$d"; done
check "daily copies are capped at 30" test "$(count daily)" = 30
check "only three stay on the server" test "$(ls "$work"/stage/factory-daily-*.age | wc -l | tr -d ' ')" = 3

# 4. A failing dump uploads nothing and leaves no partial file.
before="$(count daily)"
BACKUP_DUMP_CMD="false" BACKUP_NOW=2029-01-01-020000 "$here/backup.sh" >/dev/null 2>&1
status=$?
check "a failing dump makes the script fail" test "$status" -ne 0
check "nothing was uploaded" test "$(count daily)" = "$before"
check "no partial file is left" bash -c "! ls -a '$work/stage' | grep -q partial"
BACKUP_DUMP_CMD="true" BACKUP_NOW=2029-01-02-020000 "$here/backup.sh" >/dev/null 2>&1
status=$?
check "an empty dump is refused" test "$status" -ne 0
check "an empty dump uploads nothing" test "$(count daily)" = "$before"

# 4b. Settings come from infra/.env, and no other line of it is run.
mkdir "$work/envdir"
printf 'EMAIL_URL=smtp://a:b$(touch %s/ran)@x\nBACKUP_AGE_RECIPIENT=%s\nBACKUP_REMOTE=%s\n' "$work" "$recipient" "$work/remote2" >"$work/envdir/.env"
(cd "$work/envdir" && env -u BACKUP_AGE_RECIPIENT -u BACKUP_REMOTE BACKUP_NOW=2031-01-01-020000 "$here/backup.sh" >/dev/null 2>&1)
check "settings are read from .env" test "$(find "$work/remote2/daily" -type f 2>/dev/null | wc -l | tr -d ' ')" = 1
check "other .env lines are not executed" test ! -e "$work/ran"

# 4c. .env values may be quoted and have Windows line endings.
mkdir "$work/envdir2"
printf 'BACKUP_AGE_RECIPIENT="%s"\r\nBACKUP_REMOTE='"'"'%s'"'"'\r\n' "$recipient" "$work/remote3" >"$work/envdir2/.env"
(cd "$work/envdir2" && env -u BACKUP_AGE_RECIPIENT -u BACKUP_REMOTE BACKUP_NOW=2031-01-02-020000 "$here/backup.sh" >/dev/null 2>&1)
check "quoted .env values with CRLF work" test "$(find "$work/remote3/daily" -type f 2>/dev/null | wc -l | tr -d ' ')" = 1

# 4d. After the upload: failures, the ping, a bad retention number, a failing monthly listing.
mkdir "$work/bin"
printf '#!/usr/bin/env bash\necho "$*" >>"%s/pings"\n' "$work" >"$work/bin/curl"
chmod +x "$work/bin/curl"
rm -f "$work/stage/last-success"
RCLONE=false BACKUP_PING_URL=http://x PATH="$work/bin:$PATH" BACKUP_NOW=2032-01-01-020000 "$here/backup.sh" >/dev/null 2>&1
status=$?
check "a failing rclone fails the run" test "$status" -ne 0
check "and writes no last-success" test ! -e "$work/stage/last-success"
check "and sends no success ping" bash -c "! grep -qv '/fail' '$work/pings'"
BACKUP_PING_URL=http://x PATH="$work/bin:$PATH" BACKUP_NOW=2032-01-02-020000 "$here/backup.sh" >/dev/null 2>&1
check "a good run sends the ping" grep -qv '/fail' "$work/pings"
rm -f "$work/stage/last-success"
BACKUP_KEEP_DAILY="thirty" BACKUP_NOW=2032-01-03-020000 "$here/backup.sh" >/dev/null 2>&1
status=$?
check "a bad retention number does not fail the backup" test "$status" -eq 0
check "and last-success is written" test -s "$work/stage/last-success"
# A listing that fails (not "folder missing") must not replace the month's first copy.
printf '#!/usr/bin/env bash\n[ "$1" = lsf ] && [[ "$2" == */monthly ]] && exit 5\nexec rclone "$@"\n' >"$work/rclone-flaky"
chmod +x "$work/rclone-flaky"
first="$(age -d -i "$work/key.txt" "$work/remote/monthly/factory-monthly-2028-02.dump.age")"
BACKUP_DUMP_CMD="printf PGDMP-later-dump" RCLONE="$work/rclone-flaky" BACKUP_NOW=2028-02-15-020000 "$here/backup.sh" >/dev/null 2>&1
check "a failed monthly listing keeps the month's first copy" test "$(age -d -i "$work/key.txt" "$work/remote/monthly/factory-monthly-2028-02.dump.age")" = "$first"

# 4e. Failure pings "<url>/fail"; two runs at once: the second refuses.
rm -f "$work/pings"
BACKUP_PING_URL=http://x/abc PATH="$work/bin:$PATH" BACKUP_DUMP_CMD=false BACKUP_NOW=2032-02-01-020000 "$here/backup.sh" >/dev/null 2>&1
check "a failed run pings /fail" grep -q "http://x/abc/fail" "$work/pings"
(
  exec 9>"$work/stage/.lock"
  flock -n 9
  BACKUP_NOW=2032-02-02-020000 "$here/backup.sh" >/dev/null 2>&1
  exit $?
)
status=$?
check "a second run at the same time is refused" test "$status" -ne 0

# 4f. A monthly copy that cannot be written is a failed run (the daily copy is still uploaded).
printf '#!/usr/bin/env bash\n[ "$1" = copyto ] && [ "$2" = --immutable ] && exit 1\nexec rclone "$@"\n' >"$work/rclone-nomonthly"
chmod +x "$work/rclone-nomonthly"
rm -f "$work/stage/last-success" "$work/pings"
RCLONE="$work/rclone-nomonthly" BACKUP_PING_URL=http://x/def PATH="$work/bin:$PATH" BACKUP_NOW=2033-05-01-020000 "$here/backup.sh" >/dev/null 2>&1
status=$?
check "a failing monthly copy fails the run" test "$status" -ne 0
check "and sends the /fail ping" grep -q "http://x/def/fail" "$work/pings"
check "and writes no last-success" test ! -e "$work/stage/last-success"
check "but the daily copy was uploaded" test -f "$work/remote/daily/factory-daily-2033-05-01-020000.dump.age"

# 5. Missing settings stop it at once.
check "no recipient: refused" bash -c "! BACKUP_AGE_RECIPIENT= '$here/backup.sh'"

latest="$(ls "$work"/remote/daily/* | tail -1)"

# 6. restore.sh refuses the live database and bad names, and restores through the commands it is given.
check "restore into factory is refused" bash -c "! '$here/restore.sh' '$latest' '$work/key.txt' factory"
check "restore with a bad name is refused" bash -c "! '$here/restore.sh' '$latest' '$work/key.txt' 'x; drop'"
printf '#!/usr/bin/env bash\ncat >"%s/restored.out"\n' "$work" >"$work/fake_restore.sh"
chmod +x "$work/fake_restore.sh"
RESTORE_CREATE_CMD="true" RESTORE_CMD="$work/fake_restore.sh" \
  "$here/restore.sh" "$latest" "$work/key.txt" restore_check >/dev/null 2>&1
# A wrong key: the new database is created, then removed again.
age-keygen -o "$work/other.txt" 2>/dev/null
printf '#!/usr/bin/env bash\necho "$@" >>"%s/created"\n' "$work" >"$work/fake_create.sh"
printf '#!/usr/bin/env bash\necho "$@" >>"%s/dropped"\n' "$work" >"$work/fake_drop.sh"
chmod +x "$work/fake_create.sh" "$work/fake_drop.sh"
printf '#!/usr/bin/env bash\ncat >/dev/null\n' >"$work/sink.sh"
chmod +x "$work/sink.sh"
RESTORE_CREATE_CMD="$work/fake_create.sh" RESTORE_DROP_CMD="$work/fake_drop.sh" RESTORE_CMD="$work/sink.sh" \
  "$here/restore.sh" "$latest" "$work/other.txt" wrong_key_db >/dev/null 2>&1
status=$?
check "a wrong key fails the restore" test "$status" -ne 0
check "and the new database is removed again" grep -q wrong_key_db "$work/dropped"
check "restore decrypts into the restore command" test "$(cat "$work/restored.out" 2>/dev/null)" = "PGDMP-fake-dump-of-x"

# 7. Optional (PG_BIN, if set, is the folder of the pg_dump matching the server's major version): a real database, backed up and restored into a new one, then compared.
if [ -n "${BACKUP_TEST_PG_URL:-}" ]; then
  url="${BACKUP_TEST_PG_URL%/*}"
  psql "$url/postgres" -qc "drop database if exists backup_test_restored" >/dev/null 2>&1
  BACKUP_DUMP_CMD="${PG_BIN:-}pg_dump --format=custom $BACKUP_TEST_PG_URL" BACKUP_NOW=2030-01-01-020000 "$here/backup.sh" >"$work/pg.log" 2>&1
  printf '#!/usr/bin/env bash\nexec %spg_restore --no-owner --exit-on-error -d "%s/$1"\n' "${PG_BIN:-}" "$url" >"$work/real_restore.sh"
  chmod +x "$work/real_restore.sh"
  printf '#!/usr/bin/env bash\nexec %screatedb --maintenance-db="%s/postgres" "$1"\n' "${PG_BIN:-}" "$url" >"$work/real_create.sh"
  chmod +x "$work/real_create.sh"
  RESTORE_CREATE_CMD="$work/real_create.sh" RESTORE_CMD="$work/real_restore.sh" \
    "$here/restore.sh" "$work/remote/daily/factory-daily-2030-01-01-020000.dump.age" "$work/key.txt" backup_test_restored >>"$work/pg.log" 2>&1
  q="select count(*) from core_user"
  check "restored database has the same rows" test "$(psql -tA "$url/backup_test_restored" -c "$q")" = "$(psql -tA "$BACKUP_TEST_PG_URL" -c "$q")"
  [ "$fails" -eq 0 ] || sed 's/^/pg: /' "$work/pg.log"
  psql "$url/postgres" -qc "drop database if exists backup_test_restored" >/dev/null 2>&1
fi

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
