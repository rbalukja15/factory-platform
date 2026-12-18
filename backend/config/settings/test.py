from .base import *  # noqa: F403

# Fast hashing and in-process Celery for tests. The database stays PostgreSQL
# (DATABASE_URL); pytest-django creates and drops test_<name>.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# WhiteNoise only serves collected files; none exist in tests.
STATIC_ROOT = None

# A throwaway company-scoped model and viewset for core/tests/test_scoping.py.
INSTALLED_APPS = [*INSTALLED_APPS, "core.tests.scoping_app"]  # noqa: F405
