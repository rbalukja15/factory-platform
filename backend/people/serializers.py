from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import Employee, check_status_dates

# Kept in the audit log when the office adds someone without typing a reason.
DEFAULT_CREATE_REASON = "Added in the app"
NUMBER_TAKEN = _("Another employee already has this terminal number.")


class EmployeeSerializer(serializers.ModelSerializer):
    """An employee for the office screens.

    `reason` goes to the audit log only. It is required to change a record and
    optional when adding one. `needs_review` is cleared by the review flow (M2),
    not by a plain edit.
    """

    full_name = serializers.CharField(read_only=True)
    reason = serializers.CharField(write_only=True, required=False, max_length=1000)

    class Meta:
        model = Employee
        fields = (
            "id",
            "external_no",
            "first_name",
            "last_name",
            "full_name",
            "status",
            "hire_date",
            "leave_date",
            "department",
            "is_shift_worker",
            "needs_review",
            "created_at",
            "updated_at",
            "reason",
        )
        read_only_fields = ("id", "full_name", "needs_review", "created_at", "updated_at")
        # The model's UniqueConstraint includes company, which the request never
        # sends; validate() checks the number against the user's company instead.
        validators: list = []  # noqa: RUF012

    def validate(self, attrs):
        if self.instance is not None and not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": _("Say why this record is changed.")})

        def value(name):
            return attrs[name] if name in attrs else getattr(self.instance, name, None)

        errors = check_status_dates(
            value("status") or Employee._meta.get_field("status").default,
            value("hire_date"),
            value("leave_date"),
        )
        if errors:
            raise serializers.ValidationError(errors)

        if "external_no" in attrs:
            taken = Employee.objects.for_user(self.context["request"].user).filter(
                external_no=attrs["external_no"]
            )
            if self.instance is not None:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                raise serializers.ValidationError({"external_no": NUMBER_TAKEN})
        return attrs
