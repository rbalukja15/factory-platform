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

## Users, roles and login

Users sign in with their email (case-insensitive) and have one company and one role: `owner`, `office`, `shift_leader` or `admin`. Migration `0003` gives users without a unique email `<username>@users.invalid`, which can't receive a reset link: fix those in the admin. `createsuperuser` asks for an email and makes an admin; give it a company in the admin, then create the other users there (role, company, and a password or "Reset password" later). `is_staff` only opens the Django admin (tick it on the change page for a second admin; `createsuperuser` sets it); what someone may do in the app comes from their role.

What each role may do is the spec section 9 table, in `core/permissions.py` as capabilities. A view asks for a capability, never a role: `permission_classes = (IsAuthenticated, can(read=Capability.VIEW_PAY_RULES, write=Capability.EDIT_PAY_RULES))`. `/api/v1/auth/me/` sends the user's capabilities so the app hides what they can't open. When you add an endpoint, add it to `ENDPOINTS` in `core/tests/test_auth.py` with the roles that may reach it.

## Audit log

Every write that changes business data calls `core.audit.record(actor, action, obj, before, after, reason)` in the same transaction (no signals, so every entry has a real reason). Take `before = audit.snapshot(obj)` before the change and `audit.snapshot(obj)` after it; for an update only the changed fields are stored. `actor` is the signed-in user, or for a system job its name (`"terminal backfill"`). Actions are `core.models.AuditAction`; add one there when a new kind of write needs it. A reason is always required.

Entries never change: the model, its queryset and a PostgreSQL trigger (migration `0004`) refuse updates and deletes, and the admin shows them read-only. Because entries point at their actor with `PROTECT`, users who leave are deactivated, not deleted; delete is switched off for users and companies in the admin. Editing a company or a user in the admin (groups and permissions included) asks for a reason and writes an entry. A password reset from the emailed link writes an entry too (who and when; passwords never enter a snapshot).

`GET /api/v1/audit/?object_type=core.company&object_id=<id>` returns one record's history, newest first. Who may read it depends on the kind of record: add a line for your model to `READ_CAPABILITY` in `core/audit.py` (users and companies need `manage_system`). A model that is not listed there has no readable history. Like every list, it is paged (`?page=`, 50 per page). Removing personal data from the log on request: `docs/audit-erasure.md`.

The app uses Django's session cookie, with CSRF on every write, login included (`/api/v1/auth/csrf/` sets the cookie). Login (the app's and the Django admin's) allows 60 attempts a minute per client address, and 5 failed attempts per email and address in 5 minutes (`core.auth.LoginFailures`), so wrong passwords sent from elsewhere can't lock a user out. Password reset is throttled per address and per email and address. Counts live in Redis, so login needs Redis up. Known limit: the factory shares one address, so someone on its network can lock a coworker out for 5 minutes by failing for their email. Forgotten passwords: "Keni harruar fjalëkalimin?" on the login page emails a link (the worker sends it; without `EMAIL_URL` it is printed in the worker's log), or an admin sets a new one in the Django admin or with `manage.py changepassword <email>`.

## Employees

`people.Employee`, at `/api/v1/employees/` (search, `status`, `department`; paged).
The terminal number (`external_no`) is unique per company. Employees are never
deleted, only marked `inactive` or `left`; every create and change is audited.

First load from a CSV (never commit the file, it holds personal data):

```bash
uv run python manage.py import_employees punonjesit.csv --dry-run   # check and count
uv run python manage.py import_employees punonjesit.csv
```

Columns and accepted formats are in `people/management/commands/import_employees.py`.
A terminal export with `employeeNoString` and `name` works as it is. Nothing is
saved if any row has a problem; running it again updates only what changed.
