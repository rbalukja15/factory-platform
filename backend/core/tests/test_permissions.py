"""Spec section 9, checked row by row against core.permissions (M1-2).

The table is written out again here instead of read from ROLE_CAPABILITIES, so a
change to one without the other fails.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from core.models import Role, User
from core.permissions import ROLE_CAPABILITIES, Capability, can, capabilities_of

C = Capability
OWN, OFF, LEAD, ADM = Role.OWNER, Role.OFFICE, Role.SHIFT_LEADER, Role.ADMIN

# capability -> roles that have it
SPEC = {
    C.VIEW_TIMESHEETS: {OWN, OFF, LEAD, ADM},  # leaders: own shifts (data rule)
    C.RESOLVE_EXCEPTIONS: {OWN, OFF, LEAD, ADM},  # leaders: own shifts (data rule)
    C.VIEW_EMPLOYEES: {OWN, OFF, LEAD, ADM},
    C.EDIT_EMPLOYEES: {OFF, ADM},
    C.REQUEST_LEAVE: {OWN, OFF, LEAD, ADM},
    C.APPROVE_LEAVE: {OWN, OFF, ADM},
    C.VIEW_PAY_RULES: {OWN, OFF, ADM},
    C.EDIT_PAY_RULES: {OFF, ADM},
    C.VIEW_PAY_RUN: {OWN, OFF, ADM},
    C.CALCULATE_PAY_RUN: {OFF, ADM},
    C.APPROVE_PAY_RUN: {OWN},
    C.MANAGE_SYSTEM: {ADM},
}


def test_spec_covers_every_capability_and_role() -> None:
    assert set(SPEC) == set(Capability)
    assert set(ROLE_CAPABILITIES) == set(Role)


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("capability", list(Capability))
def test_role_has_exactly_the_capabilities_in_the_spec(role, capability) -> None:
    user = User(email="x@example.com", role=role, is_active=True)
    assert (capability in capabilities_of(user)) == (role in SPEC[capability])


def test_anonymous_inactive_and_unknown_roles_have_nothing() -> None:
    assert capabilities_of(AnonymousUser()) == frozenset()
    assert capabilities_of(User(email="x@example.com", role=Role.ADMIN, is_active=False)) == (
        frozenset()
    )
    assert capabilities_of(User(email="x@example.com", role="janitor")) == frozenset()


class PayRulesView(APIView):
    """Stands in for a real endpoint: view for owner/office/admin, edit for office/admin."""

    permission_classes = (IsAuthenticated, can(read=C.VIEW_PAY_RULES, write=C.EDIT_PAY_RULES))

    def get(self, request):
        return Response({})

    def put(self, request):
        return Response({})


@pytest.mark.parametrize(
    ("role", "get_status", "put_status"),
    [(OWN, 200, 403), (OFF, 200, 200), (LEAD, 403, 403), (ADM, 200, 200)],
)
def test_can_splits_read_and_write(role, get_status, put_status) -> None:
    factory = APIRequestFactory()
    user = User(email="x@example.com", role=role, is_active=True)
    for method, expected in (("get", get_status), ("put", put_status)):
        request = getattr(factory, method)("/")
        force_authenticate(request, user)
        assert PayRulesView.as_view()(request).status_code == expected, (role, method)
