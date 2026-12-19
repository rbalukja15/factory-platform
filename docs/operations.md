# Operations

Backups, restore and monitoring for the production server. Server setup and deploys are in `infra/README.md`.

## Backups

What you get: every night an encrypted dump of the database, copied off the server. 30 daily and 12 monthly copies are kept off the server; the last three also stay on it. The server holds only the **public** key, so someone who breaks into it cannot read the backups.

The scripts are `infra/backup/backup.sh` (backup) and `infra/backup/restore.sh` (restore into a new database). `infra/backup/test.sh` tests both and runs in CI.

### Set it up (once, on the server)

1. **Make the key pair on your own computer**, not the server: `age-keygen -o factory-backup.key`. It prints the public key (`age1...`). Keep `factory-backup.key` in your password manager and a second copy somewhere offline (printed or on a USB stick). **Without it every backup is unreadable.** Never put it on the server except for a restore.
2. **Choose the off-server storage**: any provider rclone supports (Backblaze B2, an S3 bucket, another server over SFTP). Use an account other than the one the server runs on, so one lost login does not take both. **Turn on versioning or object lock (or a lifecycle rule that keeps deleted files for 30 days) at the provider.** The server's login can delete files, so without this one break-in could remove the database and every backup together.
3. On the server: install `age` and `rclone`, then `rclone config` to create a remote, for example `b2`. Check with `rclone lsd b2:`.
4. In `infra/.env` set `BACKUP_AGE_RECIPIENT` (the public key), `BACKUP_REMOTE` (for example `b2:factory-backups`) and optionally `BACKUP_PING_URL`.
5. Run it once by hand and check the copy arrived:
   ```sh
   cd infra && sudo mkdir -p /var/backups/factory && sudo chown "$USER" /var/backups/factory
   ./backup/backup.sh && rclone ls b2:factory-backups   # your own remote and folder, as in BACKUP_REMOTE
   ```
6. Schedule it (`crontab -e` as the deploy user; 02:30 server time):
   ```
   30 2 * * * cd /srv/factory/infra && ./backup/backup.sh >>"$HOME/factory-backup.log" 2>&1
   ```
7. Make a free account at a dead-man's-switch service (healthchecks.io or similar), set its URL as `BACKUP_PING_URL`, and have it email you when no ping arrives for 26 hours. The 30 and 12 count backups, not days: extra manual runs push the oldest copies out sooner. A failed run also calls `<url>/fail`, which healthchecks.io turns into an instant alert. That is how a silently failing backup gets noticed.

**Do this before any real punch is stored on the server** (by push or by import).

### Restore (and the yearly test)

A backup that was never restored is not a backup. Do this once after the first backup, and again every few months.

1. Copy the private key to the server for the test: `scp factory-backup.key deploy@server:/tmp/`.
2. Fetch a copy: `rclone copy b2:factory-backups/daily/<file> /tmp/` (`rclone lsf b2:factory-backups/daily` lists them).
3. Restore into a **new** database:
   ```sh
   cd /srv/factory/infra
   ./backup/restore.sh /tmp/<file> /tmp/factory-backup.key factory_restore_test
   ```
4. Check the data is there:
   ```sh
   docker compose exec db psql -U factory factory_restore_test -c "select count(*) from core_user; select count(*) from people_employee;"
   ```
5. Clean up: `docker compose exec db dropdb -U factory factory_restore_test`, then delete the key and the copy from `/tmp` (`shred -u`).
6. Write the date and result in the table below.

`restore.sh` refuses to restore into `factory` itself. If a restore fails (wrong key, damaged file) it removes the new database again, so the same command can be run again.

### Recovering after losing the server

1. Build a new server (`infra/README.md`) and start the stack so the empty database exists, then stop `api`, `worker` and `beat`.
2. Restore the newest backup into a new database as above, but name it `factory_restore`, then rename: `docker compose exec db psql -U factory postgres -c "alter database factory rename to factory_empty" -c "alter database factory_restore rename to factory"` (disconnect everything first, hence the stopped services), and start the services again.
3. Punches since the last backup are still on the terminal for a while (its memory is limited): run the import (M2-7) from the day of the backup.

### Restore tests

| Date | Backup used | Where | Result |
|---|---|---|---|
| (not yet done on the server) | | | |

The scripts were tested against a real PostgreSQL 16 database (dump, encrypt, decrypt, restore into a new database, same row count) in development; the table is for the production server.

## Monitoring

- **Uptime:** point an external checker at `https://<domain>/api/health` and put its IP address in `HEALTH_ALLOWED_IPS` in `infra/.env` (other callers get a 404). It reports the deployed commit and the database state.
- **Backup ran:** the ping above.
- **Errors (Sentry):** not set up yet. It needs a Sentry project and its DSN; then `SENTRY_DSN` goes in `infra/.env` and the SDK into the backend and frontend. Open item of M0-6.
