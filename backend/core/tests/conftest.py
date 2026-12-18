import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from core.models import Company


@pytest.fixture
def company_a() -> Company:
    return Company.objects.create(name="Fabrika A")


@pytest.fixture
def company_b() -> Company:
    return Company.objects.create(name="Fabrika B")


@pytest.fixture
def user_a(company_a):
    return get_user_model().objects.create_user("user-a", password="x", company=company_a)


@pytest.fixture
def client_a(user_a) -> APIClient:
    client = APIClient()
    client.force_authenticate(user_a)
    return client
