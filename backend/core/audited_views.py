"""Create, change and delete with an audit entry, for views of small settings records.

    class HolidayViewSet(AuditedWriteMixin, CompanyScopedMixin, ModelViewSet): ...

Mix it in *before* `CompanyScopedMixin`. The serializer takes an optional write-only
`reason`: a create without one is logged as `create_reason`, a change needs one
(the serializer enforces it), and a delete takes `?reason=`.
"""

from contextlib import contextmanager

from django.db import IntegrityError, transaction
from django.utils.functional import Promise
from rest_framework.exceptions import ValidationError

from . import audit

REASON_MAX_LENGTH = 1000


class AuditedWriteMixin:
    create_reason = "Added in the app"
    # Database constraint name -> (field, message): the answer when two requests race
    # past the serializer's own uniqueness check and the database takes only one.
    unique_constraints: dict[str, tuple[str, str | Promise]] = {}  # noqa: RUF012

    def check_before_update(self, locked) -> None:
        """Called with the row under its lock, before it changes; raise to refuse."""

    @contextmanager
    def _unique_is_a_400(self):
        try:
            with transaction.atomic():
                yield
        except IntegrityError as exc:
            for name, (field, message) in self.unique_constraints.items():
                if name in str(exc):
                    raise ValidationError({field: message}) from None
            raise

    @transaction.atomic
    def perform_create(self, serializer) -> None:
        reason = serializer.validated_data.pop("reason", "").strip() or self.create_reason
        with self._unique_is_a_400():
            super().perform_create(serializer)  # type: ignore[misc]
        obj = serializer.instance
        audit.record(
            self.request.user,  # type: ignore[attr-defined]
            audit.AuditAction.CREATE,
            obj,
            after=audit.snapshot(obj),
            reason=reason,
        )

    @transaction.atomic
    def perform_update(self, serializer) -> None:
        reason = serializer.validated_data.pop("reason")
        # The row under a lock, so "before" is what this change really replaced.
        locked = (
            type(serializer.instance).objects.select_for_update().get(pk=serializer.instance.pk)
        )
        self.check_before_update(locked)
        before = audit.snapshot(locked)
        serializer.instance = locked
        with self._unique_is_a_400():
            super().perform_update(serializer)  # type: ignore[misc]
        after = audit.snapshot(locked)
        if before != after:
            audit.record(
                self.request.user,  # type: ignore[attr-defined]
                audit.AuditAction.UPDATE,
                locked,
                before,
                after,
                reason=reason,
            )

    @transaction.atomic
    def perform_destroy(self, instance) -> None:
        reason = self.request.query_params.get("reason", "").strip()  # type: ignore[attr-defined]
        if not reason:
            raise ValidationError({"reason": "Say why this record is deleted."})
        if len(reason) > REASON_MAX_LENGTH:
            raise ValidationError({"reason": f"At most {REASON_MAX_LENGTH} characters."})
        before = audit.snapshot(instance)
        # Written first: the entry names the record, and it is rolled back with it on failure.
        audit.record(
            self.request.user,  # type: ignore[attr-defined]
            audit.AuditAction.DELETE,
            instance,
            before=before,
            reason=reason,
        )
        instance.delete()
