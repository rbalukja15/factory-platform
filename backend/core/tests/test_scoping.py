"""A user of one company can never reach another company's records (M1-1)."""

from pathlib import Path

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.views import APIView

from core.models import Company, CompanyScopedModel, User
from core.scoping import CompanyScopedMixin
from core.tests.scoping_app.models import Widget

# Views under /api/ that hold no company data, or reach only the user's own company
# by construction. Anything else under /api/ must use CompanyScopedMixin.
UNSCOPED_API_VIEWS = {
    "health",  # liveness, no data
    "schema",  # OpenAPI document, no data
    "docs",  # Swagger UI, no data
    "ingest-hikvision",  # the device's token is its credential; tested in attendance
    "current-company",  # returns request.user.company, tested in test_company.py
    # Sign-in and the signed-in user's own record, tested in test_auth.py.
    "auth-csrf",
    "auth-login",
    "auth-logout",
    "auth-me",
    "auth-password-reset",
    "auth-password-reset-confirm",
}

# Models that are not business records of one company.
UNSCOPED_MODELS = {Company, User}


def _api_patterns(patterns=None, prefix=""):
    for pattern in get_resolver().url_patterns if patterns is None else patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from _api_patterns(pattern.url_patterns, route)
        elif isinstance(pattern, URLPattern) and route.startswith("api/"):
            yield route, pattern


def test_every_api_view_is_company_scoped() -> None:
    unscoped = []
    for route, pattern in _api_patterns():
        if pattern.name in UNSCOPED_API_VIEWS:
            continue
        view_class = getattr(pattern.callback, "cls", None)
        if not (
            isinstance(view_class, type)
            and issubclass(view_class, APIView)
            and issubclass(view_class, CompanyScopedMixin)
        ):
            unscoped.append(route)
    assert unscoped == []


def test_the_walk_finds_the_api_views() -> None:
    # Guards the test above against a walk that silently finds nothing.
    names = {pattern.name for _, pattern in _api_patterns()}
    assert names >= UNSCOPED_API_VIEWS


def _is_local(model) -> bool:
    path = Path(apps.get_app_config(model._meta.app_label).path)
    return settings.BASE_DIR in path.parents and ".venv" not in path.parts


def test_every_business_model_is_company_scoped() -> None:
    local_models = [m for m in apps.get_models() if _is_local(m)]
    assert Widget in local_models
    unscoped = [
        m._meta.label
        for m in local_models
        if m not in UNSCOPED_MODELS and not issubclass(m, CompanyScopedModel)
    ]
    assert unscoped == []
    # A model that swaps in its own manager loses for_user(), and the mixin would
    # only fail at request time.
    no_for_user = [
        m._meta.label
        for m in local_models
        if issubclass(m, CompanyScopedModel) and not hasattr(m._default_manager, "for_user")
    ]
    assert no_for_user == []


@pytest.mark.django_db
class TestQuerySet:
    def test_for_user_returns_only_the_users_company(self, user_a, company_a, company_b):
        mine = Widget.objects.create(company=company_a, name="a")
        Widget.objects.create(company=company_b, name="b")
        assert list(Widget.objects.for_user(user_a)) == [mine]
        assert list(Widget.objects.for_company(company_b).values_list("name", flat=True)) == ["b"]

    def test_for_user_returns_nothing_without_a_company(self, company_a, django_user_model):
        Widget.objects.create(company=company_a, name="a")
        nobody = django_user_model.objects.create_user(
            "nobody@example.com", password="x", is_superuser=True
        )
        assert Widget.objects.for_user(nobody).count() == 0
        assert Widget.objects.for_user(AnonymousUser()).count() == 0


@pytest.mark.django_db
@pytest.mark.urls("core.tests.scoping_app.urls")
class TestScopedViewSet:
    @pytest.fixture
    def widgets(self, company_a, company_b):
        return (
            Widget.objects.create(company=company_a, name="mine"),
            Widget.objects.create(company=company_b, name="theirs"),
        )

    def test_list_shows_only_own_company(self, client_a, widgets):
        response = client_a.get("/widgets/")
        assert response.status_code == 200
        assert [w["name"] for w in response.json()["results"]] == ["mine"]

    def test_other_companys_record_is_not_found(self, client_a, widgets):
        _, theirs = widgets
        url = f"/widgets/{theirs.id}/"
        assert client_a.get(url).status_code == 404
        assert client_a.patch(url, {"name": "x"}, format="json").status_code == 404
        assert client_a.delete(url).status_code == 404
        theirs.refresh_from_db()
        assert theirs.name == "theirs"

    def test_create_always_uses_the_users_company(self, client_a, company_a, company_b):
        response = client_a.post(
            "/widgets/", {"name": "new", "company": str(company_b.id)}, format="json"
        )
        assert response.status_code == 201
        assert Widget.objects.get(name="new").company == company_a

    def test_update_cannot_move_a_record_to_another_company(
        self, client_a, widgets, company_a, company_b
    ):
        mine, _ = widgets
        response = client_a.patch(
            f"/widgets/{mine.id}/", {"name": "renamed", "company": str(company_b.id)}, format="json"
        )
        assert response.status_code == 200
        mine.refresh_from_db()
        assert (mine.name, mine.company_id) == ("renamed", company_a.id)

    def test_user_without_company_sees_nothing_and_cannot_create(self, widgets, django_user_model):
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_authenticate(
            django_user_model.objects.create_user("nobody@example.com", password="x")
        )
        assert client.get("/widgets/").json()["results"] == []
        assert client.post("/widgets/", {"name": "x"}, format="json").status_code == 403
