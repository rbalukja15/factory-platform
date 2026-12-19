import re

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from core.audited_views import AuditedWriteMixin
from core.permissions import Capability, can
from core.scoping import CompanyScopedMixin

from .models import Holiday
from .serializers import DATE_TAKEN, HolidaySerializer

# ASCII digits only: str.isdigit() also accepts "²", which int() refuses.
YEAR = re.compile(r"(19|20|21)[0-9]{2}")


@extend_schema(
    parameters=[
        OpenApiParameter("year", int, description="Only this calendar year."),
        OpenApiParameter(
            "reason",
            str,
            description="Required on DELETE: why the holiday goes. Kept in the history.",
        ),
    ]
)
class HolidayViewSet(
    AuditedWriteMixin,
    CompanyScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Public holidays (spec section 3.5). Timesheets read them; the admin keeps them."""

    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
    permission_classes = (
        IsAuthenticated,
        can(read=Capability.VIEW_TIMESHEETS, write=Capability.MANAGE_SYSTEM),
    )
    http_method_names = ("get", "post", "patch", "delete", "head", "options")
    # About fifteen a year, asked for a year at a time.
    pagination_class = None
    create_reason = "Holiday added in the app"
    unique_constraints = {"timesheets_holiday_date_unique": ("date", str(DATE_TAKEN))}  # noqa: RUF012

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list" and (year := self.request.query_params.get("year")):
            if not YEAR.fullmatch(year):
                raise ValidationError({"year": "A four-digit year."})
            queryset = queryset.filter(date__year=int(year))
        return queryset
