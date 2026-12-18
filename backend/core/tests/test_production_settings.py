"""Production-only settings, checked through real requests.

The rest of the suite runs on config.settings.test; this file applies the security
values from config.settings.production on top, so editing them breaks a test.
"""

import importlib
import os
import subprocess
import sys

import pytest
from django.conf import settings
from django.test import override_settings
from rest_framework.test import APIClient

PRODUCTION_KEYS = [
    "DEBUG",
    "SECURE_PROXY_SSL_HEADER",
    "SECURE_SSL_REDIRECT",
    "SECURE_REDIRECT_EXEMPT",
    "SECURE_HSTS_SECONDS",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "SPECTACULAR_SETTINGS",
]


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "testserver")
    monkeypatch.setenv("EMAIL_URL", "smtp+tls://user:pass@smtp.example.com:587")
    monkeypatch.delenv("DJANGO_SECURE_SSL_REDIRECT", raising=False)
    sys.modules.pop("config.settings.production", None)
    module = importlib.import_module("config.settings.production")
    values = {key: getattr(module, key) for key in PRODUCTION_KEYS}
    with override_settings(**values):
        yield APIClient()


@pytest.mark.django_db
def test_health_answers_plain_http(production: APIClient) -> None:
    assert production.get("/api/health").status_code == 200


def test_other_paths_redirect_to_https(production: APIClient) -> None:
    response = production.get("/admin/")

    assert response.status_code == 301
    assert response["Location"].startswith("https://")


SCHEMA_REQUEST = """
import django
django.setup()
from django.test import Client
print(Client().get("/api/schema/", secure=True).status_code)
"""


def test_schema_is_hidden_from_anonymous_users() -> None:
    # drf-spectacular reads SERVE_PERMISSIONS once, when its views are imported, so
    # override_settings cannot reach it. Ask a fresh process on production settings.
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_ALLOWED_HOSTS": "testserver",
        "EMAIL_URL": "smtp+tls://user:pass@smtp.example.com:587",
    }
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", SCHEMA_REQUEST],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert result.stdout.strip().splitlines()[-1] in ("401", "403")


def test_production_refuses_to_start_without_email(monkeypatch) -> None:
    # Without it, password reset links would only be printed to the log.
    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "testserver")
    monkeypatch.delenv("EMAIL_URL", raising=False)
    sys.modules.pop("config.settings.production", None)
    with pytest.raises(ImproperlyConfigured, match="EMAIL_URL"):
        importlib.import_module("config.settings.production")
