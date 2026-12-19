"""The audit log service (spec section 3.1).

Every write that changes business data calls `record()` in the same transaction,
with an explicit reason. There are no signals: a write without a reason is a bug
the caller has to fix, not something to fill in after the fact.

    before = audit.snapshot(employee)
    employee.status = "left"
    employee.save()
    audit.record(request.user, "update", employee, before, audit.snapshot(employee),
                 reason=serializer.validated_data["reason"])

Who may read an object's history is `READ_CAPABILITY`, one line per model.
"""

import json
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

from .models import AuditAction, AuditLog, AuditLogImmutableError, Company
from .permissions import Capability

__all__ = ["READ_CAPABILITY", "AuditAction", "AuditLogImmutableError", "record", "snapshot"]

# The capability a user needs to read the history of a kind of record, by model
# label. A model that is not here has no readable history through the API.
READ_CAPABILITY: dict[str, Capability] = {
    "core.company": Capability.MANAGE_SYSTEM,
    "core.user": Capability.MANAGE_SYSTEM,
    # Office and admin only: a history holds every old value and reason, so shift
    # leaders, who may read the list, do not see it (Mario, 2026-12-19).
    "people.employee": Capability.EDIT_EMPLOYEES,
    # Settings: the admin, like the rest of Settings (spec section 9).
    "shifts.shifttemplate": Capability.MANAGE_SYSTEM,
    "shifts.detectionsettings": Capability.MANAGE_SYSTEM,
    "timesheets.holiday": Capability.MANAGE_SYSTEM,
}

# Never copied into the log, whatever the model.
_ALWAYS_LEFT_OUT = {"id", "created_at", "updated_at", "password"}

SYSTEM = "system"


def _json(value: Any) -> Any:
    """Plain JSON: UUIDs, dates and decimals become strings, as the API shows them."""
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


def snapshot(obj: models.Model) -> dict[str, Any]:
    """The record's own fields as JSON, for `before` and `after`.

    Foreign keys are stored as the related id, many-to-many fields (once the
    record is saved) as the sorted related ids. Fields a model lists in
    `audit_exclude` are left out.
    """
    left_out = _ALWAYS_LEFT_OUT | set(getattr(obj, "audit_exclude", ()))
    values = {
        field.name: getattr(obj, field.attname)
        for field in obj._meta.concrete_fields
        if field.name not in left_out
    }
    if obj.pk is not None and not obj._state.adding:
        for field in obj._meta.many_to_many:
            if field.name not in left_out:
                values[field.name] = sorted(getattr(obj, field.name).values_list("pk", flat=True))
    return _json(values)


def _company_id_of(obj: models.Model, actor):
    if isinstance(obj, Company):
        return obj.pk
    return getattr(obj, "company_id", None) or getattr(actor, "company_id", None)


def record(
    actor,
    action: str,
    obj: models.Model,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str = "",
    *,
    company: Company | None = None,
) -> AuditLog:
    """Write one audit entry for a change to `obj`.

    `actor` is the signed-in user, or for a system job its name ("terminal
    backfill") or None. `before` is None for a create and `after` None for a
    delete; when both are given only the keys whose values differ are kept.
    `company` defaults to the record's company, then the actor's.
    """
    if action not in AuditAction.values:
        raise ValueError(f"Unknown audit action {action!r}; add it to AuditAction.")
    if not reason or not reason.strip():
        raise ValueError("An audit entry needs a reason.")

    if actor is None or isinstance(actor, str):
        user, label = None, actor or SYSTEM
    elif getattr(actor, "is_authenticated", False):
        user, label = actor, actor.get_username()
    else:
        raise ValueError("The actor must be a signed-in user or the name of a system job.")

    before, after = _json(before), _json(after)
    if before is not None and after is not None:
        changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
        before = {k: v for k, v in before.items() if k in changed}
        after = {k: v for k, v in after.items() if k in changed}

    return AuditLog.objects.create(
        company_id=company.pk if company else _company_id_of(obj, user),
        actor=user,
        actor_label=label[: AuditLog._meta.get_field("actor_label").max_length],
        action=action,
        object_type=ContentType.objects.get_for_model(obj),
        object_id=str(obj.pk),
        object_repr=str(obj)[:200],
        before=before,
        after=after,
        reason=reason.strip(),
    )
