import datetime
import re

from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import DetectionSettings, ShiftTemplate

CODE_PATTERN = re.compile(r"[A-Z0-9]+")
NOT_IN_FORCE = _(
    "This version is already in force or has ended. Add a new version from a later date instead."
)
DATE_TAKEN = _("There is already a version from this date.")
MAX_SHIFT = 24 * 60
REASON_REQUIRED = _("Say why this record is changed.")


def company_today(user) -> datetime.date:
    """Today in the company's time zone: a day boundary is never the server's."""
    return timezone.now().astimezone(user.company.tz).date()


class VersionedSerializer(serializers.ModelSerializer):
    """What versioned settings share: the date a version starts, and when it may still change.

    A version that has begun is history and never changes: a new version from a later
    date replaces it. Before its date it can be corrected, with a reason.
    `partition` names the fields that say which thing the versions are of.
    """

    partition: tuple[str, ...] = ()
    effective_to = serializers.SerializerMethodField(
        help_text="Last day of this version, if a later one exists."
    )
    reason = serializers.CharField(write_only=True, required=False, max_length=1000)

    def get_effective_to(self, obj) -> datetime.date | None:
        # The list view annotates the next start for all rows at once.
        if hasattr(obj, "next_from"):
            next_from = obj.next_from
        else:
            later = type(obj).objects.filter(
                company_id=obj.company_id,
                effective_from__gt=obj.effective_from,
                **{name: getattr(obj, name) for name in self.partition},
            )
            next_from = (
                later.order_by("effective_from").values_list("effective_from", flat=True).first()
            )
        return next_from - datetime.timedelta(days=1) if next_from else None

    def _check_dates(self, attrs):
        user = self.context["request"].user
        today = company_today(user)
        starts = attrs.get("effective_from")
        if self.instance is not None:
            if not attrs.get("reason", "").strip():
                raise serializers.ValidationError({"reason": REASON_REQUIRED})
            if self.instance.effective_from <= today:
                raise serializers.ValidationError({"effective_from": NOT_IN_FORCE})
            if starts is not None and starts <= today:
                raise serializers.ValidationError({"effective_from": NOT_IN_FORCE})
        if starts is not None:
            # shortcut: a version may start on any date, even in the past (the December dry run
            # and the answers collected in M1-6 need it). Once pay is calculated, backdating must
            # be refused for locked periods; add that check here with the pay run.
            kind = {
                name: attrs.get(name, getattr(self.instance, name, None)) for name in self.partition
            }
            taken = self.Meta.model.objects.for_user(user).filter(effective_from=starts, **kind)
            if self.instance is not None:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                raise serializers.ValidationError({"effective_from": DATE_TAKEN})


class ShiftTemplateSerializer(VersionedSerializer):
    partition = ("code",)
    # Declared here so the capitals are made before the model's validator looks at it.
    code = serializers.CharField(max_length=8)
    crosses_midnight = serializers.BooleanField(read_only=True)
    duration_minutes = serializers.IntegerField(read_only=True)

    class Meta:
        model = ShiftTemplate
        fields = (
            "id",
            "code",
            "name_sq",
            "name_en",
            "start_time",
            "end_time",
            "crosses_midnight",
            "duration_minutes",
            "paid_minutes",
            "is_active",
            "effective_from",
            "effective_to",
            "created_at",
            "reason",
        )
        read_only_fields = ("id", "created_at")
        validators: list = []  # noqa: RUF012
        extra_kwargs = {"effective_from": {"required": True}}  # noqa: RUF012

    def validate_code(self, value: str) -> str:
        if self.instance is not None:
            return self.instance.code  # a version never moves to another shift
        value = value.strip().upper()
        if not CODE_PATTERN.fullmatch(value):
            raise serializers.ValidationError(_("Capital letters and digits only."))
        return value

    def validate_name_sq(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError(_("This field may not be blank."))
        return value.strip()

    def validate(self, attrs):
        self._check_dates(attrs)

        def value(name):
            return attrs[name] if name in attrs else getattr(self.instance, name)

        if self.instance is None or {"start_time", "end_time", "paid_minutes"} & attrs.keys():
            start, end = value("start_time"), value("end_time")
            if start == end:
                raise serializers.ValidationError(
                    {"end_time": _("A shift needs a start and an end that differ.")}
                )
            candidate = ShiftTemplate(start_time=start, end_time=end)
            if value("paid_minutes") > candidate.duration_minutes:
                raise serializers.ValidationError({"paid_minutes": _("More than the shift lasts.")})
        return attrs


MAX_TOLERANCE = 6 * 60
MAX_DEDUPE = 60
TOLERANCES = (
    "start_tolerance_before_minutes",
    "start_tolerance_after_minutes",
    "end_tolerance_before_minutes",
    "end_tolerance_after_minutes",
)


class DetectionSettingsSerializer(VersionedSerializer):
    class Meta:
        model = DetectionSettings
        fields = (
            "id",
            "effective_from",
            "effective_to",
            "dedupe_window_minutes",
            *TOLERANCES,
            "min_shift_minutes",
            "max_shift_minutes",
            "allow_doubles",
            "use_104_as_fallback",
            "created_at",
            "reason",
        )
        read_only_fields = ("id", "created_at")
        validators: list = []  # noqa: RUF012
        extra_kwargs = {"effective_from": {"required": True}}  # noqa: RUF012

    def validate(self, attrs):
        self._check_dates(attrs)
        errors = {}
        for name in TOLERANCES:
            if attrs.get(name, 0) > MAX_TOLERANCE:
                errors[name] = _("At most %(max)d minutes.") % {"max": MAX_TOLERANCE}
        if attrs.get("dedupe_window_minutes", 0) > MAX_DEDUPE:
            errors["dedupe_window_minutes"] = _("At most %(max)d minutes.") % {"max": MAX_DEDUPE}

        def value(name):
            if name in attrs:
                return attrs[name]
            if self.instance is not None:
                return getattr(self.instance, name)
            return DetectionSettings._meta.get_field(name).default

        if value("max_shift_minutes") > MAX_SHIFT:
            errors["max_shift_minutes"] = _("At most %(max)d minutes.") % {"max": MAX_SHIFT}
        elif value("min_shift_minutes") >= value("max_shift_minutes"):
            errors["max_shift_minutes"] = _("Must be longer than the shortest shift.")
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
