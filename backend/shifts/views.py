from django.db.models import F, Window
from django.db.models.functions import Lead
from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from core.audited_views import AuditedWriteMixin
from core.permissions import Capability, can
from core.scoping import CompanyScopedMixin

from .models import DetectionSettings, ShiftTemplate
from .serializers import (
    DATE_TAKEN,
    NOT_IN_FORCE,
    DetectionSettingsSerializer,
    ShiftTemplateSerializer,
    company_today,
)


class VersionedViewSet(
    AuditedWriteMixin,
    CompanyScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Settings that come in versions from a date (spec section 3.4), for the admin.

    Every version is listed, oldest first. Adding one never touches the others. A version
    that has not started yet can be corrected; one that has begun is history. No delete.
    """

    permission_classes = (IsAuthenticated, can(Capability.MANAGE_SYSTEM))
    # PATCH only: a full PUT would make the admin resend every field.
    http_method_names = ("get", "post", "patch", "head", "options")
    # A handful of rows by nature: never paged.
    pagination_class = None
    partition: tuple[str, ...] = ()

    def check_before_update(self, locked) -> None:
        # The serializer checked this before the row was locked; a version can have started
        # in between (midnight, or another request), so look again at what is really stored.
        if locked.effective_from <= company_today(self.request.user):
            raise ValidationError({"effective_from": NOT_IN_FORCE})

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action != "list":
            return queryset
        # The day each version stops being in force, for the whole list in one query.
        return queryset.annotate(
            next_from=Window(
                Lead("effective_from"),
                partition_by=[F(name) for name in self.partition] or None,
                order_by=F("effective_from").asc(),
            )
        )


class ShiftTemplateViewSet(VersionedViewSet):
    """Shift templates (M, A, N, D...): one row per version of each code."""

    queryset = ShiftTemplate.objects.all()
    serializer_class = ShiftTemplateSerializer
    partition = ("company", "code")
    create_reason = "Shift template version added in the app"
    unique_constraints = {  # noqa: RUF012
        "shifts_template_version_unique": (
            "effective_from",
            DATE_TAKEN,
        )
    }


class DetectionSettingsViewSet(VersionedViewSet):
    """The tolerances shift detection uses, one row per version."""

    queryset = DetectionSettings.objects.all()
    serializer_class = DetectionSettingsSerializer
    partition = ("company",)
    create_reason = "Detection settings version added in the app"
    unique_constraints = {  # noqa: RUF012
        "shifts_detection_version_unique": (
            "effective_from",
            DATE_TAKEN,
        )
    }
