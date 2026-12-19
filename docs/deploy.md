# Deploying

How the app gets onto the server and how an update goes out. After CI passes on `main`, the **Deploy** workflow (`.github/workflows/deploy.yml`) builds the two images (`factory-backend`, `factory-web`), pushes them to GitHub's registry (GHCR), waits for someone to approve, copies `infra/` to the server and runs `infra/deploy/deploy.sh`, which switches `infra/.env` to the new images, restarts what changed and checks that `/api/health` reports the new commit. Backups are in `docs/operations.md`.

## One-time setup

### 1. The server
A small EU VPS with Ubuntu 24.04 (2 vCPU and 4 GB is enough), a public IP and your SSH key added at creation (so you can log in as root once).

1. **DNS:** point the app's domain at the server's IP (an `A` record) before the first start, or Caddy cannot get the certificate.
2. **Bootstrap**, as root, with the public key the deploy job will use (make it on your computer: `ssh-keygen -t ed25519 -f factory-deploy -C factory-deploy`, no passphrase, and use `factory-deploy.pub` here):
   ```sh
   scp infra/deploy/bootstrap.sh root@<server>:
   ssh root@<server> ./bootstrap.sh "$(cat factory-deploy.pub)"
   ```
   It installs Docker, makes the `deploy` user (key login only), opens only ports 22, 80 and 443, turns off password and root SSH login, and turns on security updates. **Before closing the root session, check in a second terminal** that `ssh -i factory-deploy deploy@<server>` works.
3. As `deploy`, create `/srv/factory/infra/.env` from `infra/.env.example` (domain, secret key, database password, mail URL, and the backup settings from `docs/operations.md`). Keep `COMPOSE_FILE` as the example has it.
4. **Let the server pull the images.** The images are private. Make a GitHub token (a fine-grained or classic token with only `read:packages`) and log in once as `deploy`: `echo <token> | docker login ghcr.io -u <your github user> --password-stdin`.

### 2. GitHub
1. **Environment:** Settings → Environments → New environment `production`. Under *Required reviewers* add yourself: that is the manual approval step. Also limit it to the `main` branch (*Deployment branches*), so no other branch can deploy.
2. **Secrets of that environment:**

   | Name | Value |
   |---|---|
   | `DEPLOY_HOST` | the server's address or domain |
   | `DEPLOY_USER` | `deploy` |
   | `DEPLOY_SSH_KEY` | the private key (`factory-deploy`, whole file) |
   | `DEPLOY_KNOWN_HOSTS` | the server's host key line: `ssh-keyscan -t ed25519 <server>` run from a network you trust, and compare its fingerprint with the one in your provider's console |
3. Settings → Actions → General → Workflow permissions: leave the default; the workflow asks for the `packages: write` it needs.

### 3. First deploy
Run the **Deploy** workflow by hand (Actions → Deploy → Run workflow), approve it, and watch the log. Run it from `main`; a run from another branch is skipped. A hand-started run without a `sha` takes the latest `main` and does not check CI, so use it only for this first deploy and look at the CI result first. If a new merge is waiting for approval, reject that run before starting a rollback, or roll back on the server with `deploy.sh`. The first run builds the images and starts everything. Then:
- `https://<domain>/` shows the app; create the first admin: `ssh deploy@<server>`, `cd /srv/factory/infra && docker compose exec api python manage.py createsuperuser`.
- Sign in to `/admin/`, create the company, then run `docker compose exec api python manage.py seed_company_settings <company-id>` for the shifts, tolerances and holidays.
- `/api/health` is only for the uptime checker's IPs (`HEALTH_ALLOWED_IPS`); the deploy job checks it from inside the server.

## Every update
Merge to `main` → CI → **Deploy** starts → approve it in the Actions tab (GitHub emails the reviewers) → the server is updated. The log ends with `deployed <sha>`; if the new commit does not answer in 3 minutes, or a service (web, worker, beat, caddy, db, redis) is not running, the job fails, `infra/.env` names the previous version again, and the log prints the command to run it. The running containers are left as they are for you to look at. After each good deploy the server keeps the images of this release and the one before and removes the app's older ones (nothing else is touched; a roll-back further back pulls them again).

## Rolling back
Run the **Deploy** workflow with the `sha` of the earlier commit (it must be on `main`) (its images are kept in GHCR, so nothing is rebuilt), or on the server: `cd /srv/factory/infra && ./deploy/deploy.sh <full sha> ghcr.io/<owner>`. A migration is not undone by this: roll back only across releases whose migrations are compatible (add first, remove in a later release; see `infra/README.md`). If a migration was the problem, restore from a backup instead (`docs/operations.md`).

## Good to know
- The server keeps no copy of the repository. Each deploy copies that commit's `infra/` folder (never `infra/.env`) to `/srv/factory/infra`.
- `infra/.env` carries the image names; a plain `docker compose up -d` on the server runs what was last deployed.
- Docker publishes the ports Caddy asks for around the firewall, so only Caddy may publish ports.
- Not tested against a real server yet: the first deploy is the test. The scripts' logic is tested in CI with a stand-in Docker (`infra/deploy/test.sh`).
