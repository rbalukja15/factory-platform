import datetime

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import Company

pytestmark = pytest.mark.django_db


def test_new_company_defaults_to_tirane_time_and_albanian() -> None:
    company = Company.objects.create(name="Fabrika")
    company.refresh_from_db()
    assert company.timezone == "Europe/Tirane"
    assert str(company.tz) == "Europe/Tirane"
    assert company.locale == "sq"


def test_unknown_time_zone_is_rejected() -> None:
    company = Company(name="Fabrika", timezone="Europe/Atlantis")
    with pytest.raises(ValidationError) as exc:
        company.full_clean()
    assert "timezone" in exc.value.message_dict


def test_current_company_returns_only_the_users_own(client_a, company_a, company_b) -> None:
    response = client_a.get(reverse("current-company"))
    assert response.status_code == 200
    assert response.json() == {
        "id": str(company_a.id),
        "name": "Fabrika A",
        "nipt": "",
        "timezone": "Europe/Tirane",
        "locale": "sq",
        "counting_starts_on": "2027-01-01",
    }


def test_current_company_is_404_for_a_user_without_one(django_user_model) -> None:
    client = APIClient()
    client.force_authenticate(
        django_user_model.objects.create_user("nobody@example.com", password="x")
    )
    assert client.get(reverse("current-company")).status_code == 404


def test_current_company_needs_login() -> None:
    assert APIClient().get(reverse("current-company")).status_code == 403


def test_counting_starts_on_1_january_2027_by_default() -> None:
    company = Company.objects.create(name="Fabrika")
    company.refresh_from_db()
    assert company.counting_starts_on == datetime.date(2027, 1, 1)
