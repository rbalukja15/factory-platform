import logging
import uuid

from django.apps import apps
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import connection, models, transaction
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from . import audit
from .models import AuditLog
from .permissions import has_capability
from .scoping import CompanyScopedMixin
from .serializers import AuditLogSerializer, CompanySerializer

logger = logging.getLogger(__name__)


def _database_ok() -> bool:
    try:
        # The time limit applies to this check only, so a stalled database answers 503
        # instead of holding a web worker; long jobs elsewhere are not affected.
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '3s'")
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("health: database check failed")
        return False
    return True


_HEALTH = inline_serializer(
    name="Health",
    fields={
        "status": serializers.CharField(),
        "sha": serializers.CharField(),
        "database": serializers.CharField(),
    },
)


# 503 has the same body, so a client can tell "database down" from "server unreachable".
@extend_schema(responses={200: _HEALTH, 503: _HEALTH})
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    """Liveness for Caddy, the uptime check and deploys: reports the running commit."""
    db_ok = _database_ok()
    return Response(
        {
            "status": "ok" if db_ok else "error",
            "sha": settings.GIT_SHA,
            "database": "ok" if db_ok else "unavailable",
        },
        status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@extend_schema(responses={200: CompanySerializer})
@api_view(["GET"])
def current_company(request: Request) -> Response:
    """The signed-in user's company: name, time zone and language for the app shell.

    There is no list or lookup by id: a user can only ever reach their own company.
    """
    company = request.user.company  # type: ignore[union-attr]
    if company is None:
        raise NotFound("This user is not assigned to a company.")
    return Response(CompanySerializer(company).data)


@extend_schema(
    parameters=[
        OpenApiParameter(
            "object_type", str, required=True, description="Model label, e.g. `core.company`."
        ),
        OpenApiParameter("object_id", str, required=True),
    ]
)
class AuditLogView(CompanyScopedMixin, ListAPIView):
    """The history of one record, newest first (spec section 10: `audit/?object=`).

    Read only: entries are written by `core.audit.record()` and never change.
    Who may read a record's history depends on its kind (`core.audit.READ_CAPABILITY`).
    """

    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("object_type")

    def get_queryset(self):
        object_type = self.request.query_params.get("object_type", "")
        object_id = self.request.query_params.get("object_id", "")
        if not object_type or not object_id:
            raise ValidationError({"detail": "object_type and object_id are required."})
        if len(object_id) > AuditLog._meta.get_field("object_id").max_length:
            raise ValidationError({"object_id": "Too long."})
        capability = audit.READ_CAPABILITY.get(object_type.lower())
        if capability is None:
            raise ValidationError({"object_type": "No history is kept for this kind of record."})
        if not has_capability(self.request.user, capability):
            raise PermissionDenied()
        model = apps.get_model(object_type)
        if isinstance(model._meta.pk, models.UUIDField):
            # Stored lower-case; an id in another case would look like "no history".
            try:
                object_id = str(uuid.UUID(object_id))
            except ValueError:
                raise ValidationError({"object_id": "Not a valid id."}) from None
        content_type = ContentType.objects.get_for_model(model)
        # `-pk` breaks ties, so entries made in the same instant keep one order across pages.
        return (
            super()
            .get_queryset()
            .filter(object_type=content_type, object_id=object_id)
            .order_by("-created_at", "-pk")
        )
