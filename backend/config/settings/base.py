"""Settings shared by every environment.

Everything secret or environment-specific comes from environment variables
(see backend/.env.example). Nothing secret has a default here.
"""

from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()


def _redis_db(url: str, db: int) -> str:
    """The same Redis server with another database number."""
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=f"/{db}"))


# A local .env is optional and never committed; real environments set variables directly.
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)


# Commit being run, baked into the image at build time; /api/health reports it.
GIT_SHA = env.str("GIT_SHA", default="unknown")

SECRET_KEY = env.str("DJANGO_SECRET_KEY")
if not SECRET_KEY.strip():
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is empty")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "core",
    "people",
    "attendance",
    "shifts",
    "timesheets",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Database: postgres://user:password@host:5432/name
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
# Fail fast (and let /api/health answer 503) when the database host is unreachable.
DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = 3
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "core.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Albanian first, English second. Timestamps are stored in UTC; every day boundary
# uses the company's own time zone (Europe/Tirane), never the server's.
LANGUAGE_CODE = "sq"
LANGUAGES = [("sq", "Shqip"), ("en", "English")]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT: Path | None = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Same-origin PWA: plain session cookies with CSRF, no tokens in the browser.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Every list is paged, so a list that grows (history, employees) never comes back whole.
    "DEFAULT_PAGINATION_CLASS": "core.pagination.PagePagination",
    # Only the sign-in endpoints throttle (core.auth); counts live in CACHES.
    # Failed logins per email and address are counted by core.auth.LoginFailures.
    "DEFAULT_THROTTLE_RATES": {
        # The whole factory may share one address, so this one is generous.
        "auth_ip": "60/min",
        # Password reset requests per email and address: caps the mail sent to one inbox.
        "auth_email": "5/min",
    },
    # Caddy is the one proxy in front of Django: the client's address is the last
    # one it adds to X-Forwarded-For. Anything before it was sent by the client.
    "NUM_PROXIES": env.int("DJANGO_NUM_PROXIES", default=1),
}

# Shared by every web worker, so a throttle counts across all of them.
# Its own Redis database: clear() empties the whole database, which must never
# take the Celery queue (REDIS_URL) with it.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env.str("CACHE_URL", default=_redis_db(env.str("REDIS_URL"), 1)),
        "KEY_PREFIX": "cache",
    }
}

# Shift leaders sign in on their phones; don't make them do it every week.
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
# Password reset links expire after three days.
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3

# EMAIL_URL as django-environ reads it: smtp+tls://user:password@host:587.
# Without it, mail is printed to the log (development only; production requires it).
vars().update(env.email_url("EMAIL_URL", default="consolemail://"))
DEFAULT_FROM_EMAIL = env.str("DEFAULT_FROM_EMAIL", default="Fabrika <noreply@localhost>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

SPECTACULAR_SETTINGS = {
    "TITLE": "Factory platform API",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Company.locale and User.language share one choice set: one enum in the schema.
    "ENUM_NAME_OVERRIDES": {"LanguageEnum": "config.settings.base.LANGUAGES"},
    # Separate request and response types, so the app is not asked to send read-only
    # fields (id, full_name) and does not expect write-only ones (reason) back.
    "COMPONENT_SPLIT_REQUEST": True,
}

# Celery: Redis as broker. Results are not needed yet.
CELERY_BROKER_URL = env.str("REDIS_URL")
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = "UTC"
# A task running when its worker dies is run again: every task must be safe to repeat.
CELERY_TASK_ACKS_LATE = True
# Redis re-delivers an unacknowledged task after this long; keep it above the slowest job.
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 6 * 3600}
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Scheduled jobs (nightly terminal backfill, daily exception summary) are added here.
CELERY_BEAT_SCHEDULE: dict = {}
# /app is not writable by the app user in the image; beat keeps its state file in /tmp.
CELERY_BEAT_SCHEDULE_FILENAME = "/tmp/celerybeat-schedule"  # noqa: S108

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "filters": {"redact_ingest_token": {"()": "attendance.logfilters.RedactIngestToken"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "plain",
            # On the handler, so every logger's lines are covered, not one.
            "filters": ["redact_ingest_token"],
        },
    },
    "root": {"handlers": ["console"], "level": env.str("LOG_LEVEL", default="INFO")},
    # Django logs "Not Found: <path>" for every 4xx and 5xx answer.
    "loggers": {"django.request": {"filters": ["redact_ingest_token"]}},
}

# The terminal's push endpoint takes plain HTTP only where this is off (local work).
INGEST_REQUIRE_HTTPS = env.bool("INGEST_REQUIRE_HTTPS", default=True)
# Largest body the ingest endpoint stores (a pushed event can carry a face image). Only
# that view reads past Django's own 2.5 MB form limit, which stays for every other view.
INGEST_MAX_BODY_BYTES = env.int("INGEST_MAX_BODY_BYTES", default=20 * 1024 * 1024)
