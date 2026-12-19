# One image for api, worker and beat.
FROM python:3.13.18-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.production

# Same uv version that wrote uv.lock; bump both together.
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv

WORKDIR /app

# Dependencies first so code changes don't reinstall them.
ARG UV_GROUPS="--no-dev"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen ${UV_GROUPS}

# Code and static files stay owned by root: the app user can read them, not change them.
COPY . .
RUN DJANGO_SECRET_KEY=collectstatic EMAIL_URL=consolemail:// DATABASE_URL=postgres://x@localhost/x REDIS_URL=redis://localhost \
    DJANGO_ALLOWED_HOSTS=localhost python manage.py collectstatic --noinput \
    && useradd --system --uid 1000 --home /app app
USER app

# Commit being built; /api/health reports it.
ARG GIT_SHA=unknown
ENV GIT_SHA=${GIT_SHA}

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
