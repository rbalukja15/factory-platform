# Backend

Django 5.2 LTS + Django REST Framework, PostgreSQL 16, Celery with Redis. Python 3.13, dependencies managed with [uv](https://docs.astral.sh/uv/).

## Run with Docker

```sh
cd backend
GIT_SHA=$(git rev-parse --short HEAD) docker compose up --build
```

- http://localhost:8000/api/health returns `{"status": "ok", "sha": "...", "database": "ok"}` (503 if the database is down)
- http://localhost:8000/api/schema/ is the OpenAPI schema, http://localhost:8000/api/docs/ the Swagger UI
- http://localhost:8000/admin/ (create a user with `docker compose exec api python manage.py createsuperuser`)

Services: `api` (runserver, runs migrations on start), `worker` and `beat` (Celery), `db`, `redis`. Set `POSTGRES_PORT` if 5432 is taken on your machine. The full stack with Caddy and the web app is in [`infra/`](../infra/README.md).

## Run without Docker

Needs PostgreSQL and Redis running locally.

```sh
cd backend
cp .env.example .env        # then set DJANGO_SECRET_KEY and DATABASE_URL
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
uv run celery -A config worker -l info   # in another terminal
```

## Tests and lint

```sh
uv run pytest               # uses DATABASE_URL; creates and drops test_<name> on PostgreSQL
uv run ruff check .
uv run ruff format .
uv run mypy .               # lenient for now; settings in pyproject.toml
```

CI (`.github/workflows/ci.yml`) also fails when a model change has no migration (`manage.py makemigrations --check`) or when `frontend/openapi.yaml` is out of date with the API.

In Docker: `docker compose exec api pytest`.

## Settings

The settings module comes from the real environment (`DJANGO_SETTINGS_MODULE`), not from `.env`, which is read too late to choose it. Without it, `manage.py` uses `local`; `wsgi.py`, `asgi.py` and Celery use `production`.

`config/settings/`: `base` (shared), `local` (DEBUG on), `test`, `production` (HTTPS behind Caddy, secure cookies, HSTS, schema only for staff). Everything secret or per-environment comes from environment variables, documented in `.env.example`. There are no defaults for secrets, so a missing variable fails loudly at start. In production, `DJANGO_ALLOWED_HOSTS` is needed by api, worker and beat, and must include the internal service name (`api`) or in-network health checks get a 400.

Timestamps are stored in UTC (`TIME_ZONE = "UTC"`); day boundaries use the company's time zone (Europe/Tirane), per `docs/spec.md`.

## Company scoping

Every business model inherits `core.models.CompanyScopedModel` (company FK, UUID pk, timestamps). Views read through `Model.objects.for_user(request.user)`, or use `core.scoping.CompanyScopedMixin` on DRF views, which filters by the user's company and sets it on create and update. The mixin does not check links: a serializer's related fields to scoped models must also limit their queryset to the user's company. A user without a company sees no business data, superusers included: assign one in the admin. `core/tests/test_scoping.py` fails when a view under `/api/` or a model in our apps is not scoped; the short exemption lists live in that test.
