from contextlib import contextmanager

from django.db import IntegrityError, transaction
from django.db.models import Q, Value
from django.db.models.functions import Concat
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core import audit
from core.permissions import Capability, can
from core.scoping import CompanyScopedMixin

from .models import Employee, EmployeeStatus, check_status_dates
from .serializers import DEFAULT_CREATE_REASON, NUMBER_TAKEN, EmployeeSerializer

STATUS_FIELDS = ("status", "hire_date", "leave_date")


@contextmanager
def _number_taken_is_a_400():
    """Two requests for the same number at once: the serializer passed both, the database
    takes one. The other gets the same answer as if it had come second."""
    try:
        with transaction.atomic():
            yield
    except IntegrityError as exc:
        if "people_employee_external_no_unique" not in str(exc):
            raise
        raise ValidationError({"external_no": NUMBER_TAKEN}) from None


@extend_schema(
    parameters=[
        OpenApiParameter("search", str, description="Part of the name or terminal number."),
        OpenApiParameter("status", str, enum=EmployeeStatus.values),
        OpenApiParameter("department", str),
    ]
)
class EmployeeViewSet(
    CompanyScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Employees of the user's company (spec section 3.2).

    No delete: people leave (status `left`), and their punches and payslips
    keep pointing at them. Every create and change writes an audit entry.
    """

    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer
    permission_classes = (
        IsAuthenticated,
        can(read=Capability.VIEW_EMPLOYEES, write=Capability.EDIT_EMPLOYEES),
    )
    # PATCH only: a full PUT would make the office resend every field.
    http_method_names = ("get", "post", "patch", "head", "options")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action != "list":
            return queryset
        params = self.request.query_params
        if status := params.get("status"):
            if status not in EmployeeStatus.values:
                raise ValidationError({"status": f"One of {', '.join(EmployeeStatus.values)}."})
            queryset = queryset.filter(status=status)
        if department := params.get("department"):
            queryset = queryset.filter(department=department)
        if search := params.get("search", "").strip():
            queryset = queryset.annotate(
                search_name=Concat("first_name", Value(" "), "last_name")
            ).filter(
                Q(external_no__istartswith=search)
                | Q(search_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        return queryset

    @transaction.atomic
    def perform_create(self, serializer) -> None:
        reason = serializer.validated_data.pop("reason", "").strip() or DEFAULT_CREATE_REASON
        with _number_taken_is_a_400():
            super().perform_create(serializer)
        employee = serializer.instance
        audit.record(
            self.request.user,
            audit.AuditAction.CREATE,
            employee,
            after=audit.snapshot(employee),
            reason=reason,
        )

    @transaction.atomic
    def perform_update(self, serializer) -> None:
        data = serializer.validated_data
        reason = data.pop("reason")
        # The record under a row lock: another edit may have landed since validate()
        # read it. The rules are checked again on this row, the change is applied to
        # it (so the other edit's fields are kept), and "before" is what was replaced.
        locked = Employee.objects.select_for_update().get(pk=serializer.instance.pk)
        errors = check_status_dates(
            *(data[name] if name in data else getattr(locked, name) for name in STATUS_FIELDS)
        )
        if errors:
            raise ValidationError({field: str(message) for field, message in errors.items()})
        before = audit.snapshot(locked)
        serializer.instance = locked
        with _number_taken_is_a_400():
            super().perform_update(serializer)
        after = audit.snapshot(locked)
        if before != after:
            audit.record(
                self.request.user,
                audit.AuditAction.UPDATE,
                locked,
                before,
                after,
                reason=reason,
            )

    @extend_schema(responses={200: {"type": "array", "items": {"type": "string"}}})
    @action(detail=False, pagination_class=None)
    def departments(self, request):
        """Departments in use, for the form's suggestions."""
        names = (
            super()
            .get_queryset()
            .exclude(department="")
            .order_by("department")
            .values_list("department", flat=True)
            .distinct()
        )
        return Response(list(names))
