from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import Holiday

DATE_TAKEN = _("There is already a holiday on this day.")


class HolidaySerializer(serializers.ModelSerializer):
    """`reason` goes to the audit log only: optional when adding, required to change."""

    reason = serializers.CharField(write_only=True, required=False, max_length=1000)

    class Meta:
        model = Holiday
        fields = ("id", "date", "name", "is_paid", "created_at", "reason")
        read_only_fields = ("id", "created_at")
        # The model's UniqueConstraint includes company, which the request never sends.
        validators: list = []  # noqa: RUF012

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError(_("This field may not be blank."))
        return value.strip()

    def validate(self, attrs):
        if self.instance is not None and not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": _("Say why this record is changed.")})
        if "date" in attrs:
            taken = Holiday.objects.for_user(self.context["request"].user).filter(
                date=attrs["date"]
            )
            if self.instance is not None:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                raise serializers.ValidationError({"date": DATE_TAKEN})
        return attrs
