#!/usr/bin/env bash
# Restore a backup into a NEW database, to check it or to recover (M0-6).
#
#   restore.sh <backup.dump.age> <age-private-key-file> <new-database-name>
#
# The private key is never kept on the server: copy it over for the restore, then delete it.
# The target must be a name that does not exist yet. Restoring over the live "factory"
# database is refused here; recovery steps for that are in docs/operations.md.
set -euo pipefail

[ "$#" -eq 3 ] || { echo "usage: $0 <backup.dump.age> <age-private-key-file> <new-database-name>" >&2; exit 2; }
file="$1" key="$2" target="$3"
[ -f "$file" ] || { echo "no such backup: $file" >&2; exit 2; }
[ -f "$key" ] || { echo "no such key file: $key" >&2; exit 2; }
case "$target" in
  factory | postgres | template0 | template1)
    echo "refusing to restore into '$target': give a new name, e.g. factory_restore_test" >&2
    exit 2
    ;;
esac
[[ "$target" =~ ^[a-z_][a-z0-9_]*$ ]] || { echo "database name: lower-case letters, digits and _ only" >&2; exit 2; }

CREATE_CMD="${RESTORE_CREATE_CMD:-docker compose exec -T db createdb -U factory}"
DROP_CMD="${RESTORE_DROP_CMD:-docker compose exec -T db dropdb -U factory}"
RESTORE_CMD="${RESTORE_CMD:-docker compose exec -T db pg_restore -U factory --no-owner --exit-on-error -d}"

# shellcheck disable=SC2086
$CREATE_CMD "$target"
# shellcheck disable=SC2086
if ! age -d -i "$key" "$file" | $RESTORE_CMD "$target"; then
  # Leave nothing half-made, so the same command can be run again.
  echo "restore failed (wrong key, damaged file?); removing '$target'" >&2
  # shellcheck disable=SC2086
  $DROP_CMD "$target" || echo "could not remove '$target'; drop it by hand before retrying" >&2
  exit 1
fi
echo "restored into database '$target'"
