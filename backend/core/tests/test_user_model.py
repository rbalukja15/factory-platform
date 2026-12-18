import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError

from core.models import Role

pytestmark = pytest.mark.django_db


def test_custom_user_model_is_in_place() -> None:
    # Swapping AUTH_USER_MODEL after the first migrate is not supported by Django,
    # so the custom model exists from the start.
    assert get_user_model()._meta.label == "core.User"


def test_email_is_the_login_and_is_lower_cased() -> None:
    user = get_user_model().objects.create_user("Ana.Hoxha@Fabrika.AL", password="x")
    assert user.email == "ana.hoxha@fabrika.al"
    assert get_user_model().USERNAME_FIELD == "email"
    assert not hasattr(user, "username") or user.username is None


def test_email_is_unique_whatever_the_case() -> None:
    get_user_model().objects.create_user("ana@fabrika.al", password="x")
    # Bypass the manager's normalisation: the database constraint still holds.
    with pytest.raises(IntegrityError):
        get_user_model().objects.bulk_create([get_user_model()(email="ANA@fabrika.al")])


def test_sign_in_ignores_the_case_of_the_email() -> None:
    user = get_user_model().objects.create_user("ana@fabrika.al", password="Sekret-42")
    assert authenticate(username="ANA@Fabrika.al", password="Sekret-42") == user


def test_new_user_gets_the_least_access_and_albanian() -> None:
    user = get_user_model().objects.create_user("ana@fabrika.al", password="x")
    assert (user.role, user.language) == (Role.SHIFT_LEADER, "sq")


def test_superuser_is_an_admin() -> None:
    user = get_user_model().objects.create_superuser("mario@example.com", password="x")
    assert (user.role, user.is_staff, user.is_superuser) == (Role.ADMIN, True, True)
