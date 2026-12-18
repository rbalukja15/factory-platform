"""What each role may do (spec section 9), as DRF permission classes.

The table lives here once. A view names the capability it needs, never a role:

    class EmployeeViewSet(CompanyScopedMixin, ModelViewSet):
        permission_classes = (IsAuthenticated, can(read=Capability.VIEW_EMPLOYEES,
                                                    write=Capability.EDIT_EMPLOYEES))

"Own shifts" for shift leaders is a data rule, not a capability: views that list
timesheets or exceptions narrow a shift leader's queryset to their team once teams
exist. `/api/v1/auth/me` sends the user's capabilities so the app hides what they
cannot open.
"""

from enum import StrEnum

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Role


class Capability(StrEnum):
    VIEW_TIMESHEETS = "view_timesheets"  # dashboard and timesheets (leaders: own shifts)
    RESOLVE_EXCEPTIONS = "resolve_exceptions"  # leaders: own shifts
    VIEW_EMPLOYEES = "view_employees"
    EDIT_EMPLOYEES = "edit_employees"
    REQUEST_LEAVE = "request_leave"
    APPROVE_LEAVE = "approve_leave"
    VIEW_PAY_RULES = "view_pay_rules"  # pay profiles and rule sets
    EDIT_PAY_RULES = "edit_pay_rules"
    VIEW_PAY_RUN = "view_pay_run"
    CALCULATE_PAY_RUN = "calculate_pay_run"  # calculate and review
    APPROVE_PAY_RUN = "approve_pay_run"  # approve and lock
    MANAGE_SYSTEM = "manage_system"  # devices, settings, users


C = Capability

# Spec section 9, row by row. Change the spec and this table together;
# core/tests/test_permissions.py spells the table out again on purpose.
ROLE_CAPABILITIES: dict[str, frozenset[Capability]] = {
    Role.OWNER: frozenset(
        {
            C.VIEW_TIMESHEETS,
            C.RESOLVE_EXCEPTIONS,
            C.VIEW_EMPLOYEES,
            C.REQUEST_LEAVE,
            C.APPROVE_LEAVE,
            C.VIEW_PAY_RULES,
            C.VIEW_PAY_RUN,
            C.APPROVE_PAY_RUN,
        }
    ),
    Role.OFFICE: frozenset(
        {
            C.VIEW_TIMESHEETS,
            C.RESOLVE_EXCEPTIONS,
            C.VIEW_EMPLOYEES,
            C.EDIT_EMPLOYEES,
            C.REQUEST_LEAVE,
            C.APPROVE_LEAVE,
            C.VIEW_PAY_RULES,
            C.EDIT_PAY_RULES,
            C.VIEW_PAY_RUN,
            C.CALCULATE_PAY_RUN,
        }
    ),
    Role.SHIFT_LEADER: frozenset(
        {
            C.VIEW_TIMESHEETS,
            C.RESOLVE_EXCEPTIONS,
            C.VIEW_EMPLOYEES,
            C.REQUEST_LEAVE,
        }
    ),
    Role.ADMIN: frozenset(
        {
            C.VIEW_TIMESHEETS,
            C.RESOLVE_EXCEPTIONS,
            C.VIEW_EMPLOYEES,
            C.EDIT_EMPLOYEES,
            C.REQUEST_LEAVE,
            C.APPROVE_LEAVE,
            C.VIEW_PAY_RULES,
            C.EDIT_PAY_RULES,
            C.VIEW_PAY_RUN,
            C.CALCULATE_PAY_RUN,
            C.MANAGE_SYSTEM,
        }
    ),
}


def capabilities_of(user) -> frozenset[Capability]:
    """Nothing for anonymous or inactive users, or for unknown roles."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return frozenset()
    return ROLE_CAPABILITIES.get(getattr(user, "role", ""), frozenset())


def has_capability(user, capability: Capability) -> bool:
    return capability in capabilities_of(user)


def can(read: Capability, write: Capability | None = None) -> type[BasePermission]:
    """A permission class: `read` for GET/HEAD/OPTIONS, `write` (default `read`) otherwise."""
    write_capability = write or read

    class CapabilityPermission(BasePermission):
        def has_permission(self, request, view) -> bool:
            needed = read if request.method in SAFE_METHODS else write_capability
            return has_capability(request.user, needed)

    CapabilityPermission.__name__ = f"Can_{read}_{write_capability}"
    CapabilityPermission.__qualname__ = CapabilityPermission.__name__
    return CapabilityPermission
