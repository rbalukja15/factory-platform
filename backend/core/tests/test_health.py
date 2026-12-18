import pytest
from django.db import connection
from django.test import override_settings
from rest_framework.test import APIClient

from core.tasks import ping


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.mark.django_db
@override_settings(GIT_SHA="abc1234")
def test_health_reports_ok_and_sha(client: APIClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "sha": "abc1234", "database": "ok"}


@pytest.mark.django_db
def test_health_reports_database_failure(client: APIClient, monkeypatch, caplog) -> None:
    def broken_cursor(*args, **kwargs):
        raise RuntimeError("database down")

    monkeypatch.setattr(connection, "cursor", broken_cursor)

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["status"] == "error"
    assert "database down" in caplog.text


@pytest.mark.django_db
def test_tests_run_on_postgresql() -> None:
    assert connection.vendor == "postgresql"


def test_schema_is_served(client: APIClient) -> None:
    response = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")

    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]


def test_celery_ping_task_runs() -> None:
    assert ping.delay().get(timeout=5) == "pong"
