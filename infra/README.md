# Infra

The whole app in Docker Compose: Caddy in front, the Next.js app (`web`), Django (`api`), Celery `worker` and `beat`, PostgreSQL 16 (`db`) and Redis (`redis`). One domain: Caddy sends `/api/`, `/admin/` and `/static/` to Django and everything else to Next.js.

| File | What it holds |
|---|---|
| `docker-compose.yml` | Services shared by local and production. No secrets, no published ports. |
| `docker-compose.override.yml` | Local: plain HTTP on `localhost`, DEBUG on, throwaway credentials. Compose adds it by itself. |
| `docker-compose.prod.yml` | Production: domain with automatic HTTPS, values from `infra/.env`. |
| `Caddyfile` | Routing, HTTPS, and who may read `/api/health`. |
| `.env.example` | Every variable, what it is for and whether it is required. |

## Run locally

```sh
cd infra
GIT_SHA=$(git rev-parse --short HEAD) docker compose up --build
```

- http://localhost is the app, http://localhost/admin/ the Django admin (`docker compose exec api python manage.py createsuperuser`)
- http://localhost/api/health reports the commit and database state
- Set `HTTP_PORT=8080` (in the shell or `infra/.env`) if port 80 is taken

This runs the production images (gunicorn, the Next.js standalone server), so code changes need `--build`. For day-to-day work with reload, use `backend/compose.yaml` and `npm run dev` (see the backend and frontend READMEs).

`migrate` runs the migrations and exits; `api`, `worker` and `beat` wait for it. `docker compose ps` shows it as exited (0), which is expected.

## Production

On the server, in a checkout of the repo:

```sh
cd infra
cp .env.example .env        # fill DOMAIN, DJANGO_SECRET_KEY, POSTGRES_PASSWORD
GIT_SHA=$(git rev-parse --short HEAD) docker compose up -d --build
```

`.env` sets `COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml`, so plain `docker compose` commands on the server use the production files and never the local override.

`migrate` runs on every `up` while the old `api` and `worker` still serve, so a migration that drops or renames a column breaks them for a few seconds. Split such changes over two releases (add, then remove).

Compose stops before starting anything if a required variable is missing. DNS for `DOMAIN` must point at the server and ports 80 and 443 must be open before the first start, or Let's Encrypt can't issue the certificate. The deploy job (`.github/workflows/deploy.yml`) builds the images in CI and the server pulls them instead of building; setup and rollback are in `docs/deploy.md`.

## Notes

- **Only Caddy publishes ports.** The other services use `expose:`, so nothing skips Caddy. That matters because Django trusts Caddy's `X-Forwarded-Proto` for the HTTPS redirect; Caddy replaces any value a client sends.
- **`/api/health`** answers only to loopback inside the Caddy container and the IPs in `HEALTH_ALLOWED_IPS`; others get a 404. That includes `curl` from the server's own shell, which Docker hands to Caddy from a bridge address; on the server, check it with `docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/api/health').read())"` instead. Inside the network, services call `http://api:8000/api/health` directly (the api health check does), so `api` is in `DJANGO_ALLOWED_HOSTS`.
- **Health checks:** `api` (`/api/health`), `worker` (`celery inspect ping` for itself), `web` (in `frontend/Dockerfile`), `db`, `redis`. `beat` gets one, a heartbeat task, when the first schedule lands. Compose only marks a failing container `unhealthy`; it does not restart it (`restart:` acts only when the process exits). Until monitoring arrives with M0-6, check `docker compose ps`; an alert on unhealthy containers, or an autoheal container, comes with it.
- **Images are pinned** to exact versions. Bump them on purpose, PostgreSQL only within 16.x (a major upgrade needs a dump and restore).
- **Volumes:** `pgdata` (the database), `redisdata` (queued tasks), `caddy_data` (certificates). Backups come with M0-6.
- **Building `web` needs Google Fonts:** `next build` downloads Mona Sans from fonts.googleapis.com and fonts.gstatic.com. The running app makes no request to Google.
