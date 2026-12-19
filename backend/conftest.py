"""Fixtures shared by every app's tests."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from core.models import Company, Role


@pytest.fixture
def company_a() -> Company:
    return Company.objects.create(name="Fabrika A")


@pytest.fixture
def company_b() -> Company:
    return Company.objects.create(name="Fabrika B")


@pytest.fixture
def user_a(company_a):
    return get_user_model().objects.create_user(
        "user-a@example.com", password="x", company=company_a
    )


@pytest.fixture
def client_a(user_a) -> APIClient:
    client = APIClient()
    client.force_authenticate(user_a)
    return client


@pytest.fixture(autouse=True)
def _clear_cache():
    # Login throttles count in the cache; each test starts from zero.
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def make_user(company_a):
    def make(role: str = Role.SHIFT_LEADER, email: str | None = None, **extra):
        extra.setdefault("company", company_a)
        return get_user_model().objects.create_user(
            email or f"{role}@example.com", password="Sekret-i-gjate-42", role=role, **extra
        )

    return make


@pytest.fixture
def csrf_client() -> APIClient:
    """A browser-like client: CSRF is checked, as it is for the real app."""
    return APIClient(enforce_csrf_checks=True)
