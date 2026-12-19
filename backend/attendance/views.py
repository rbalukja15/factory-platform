import logging

from django.conf import settings
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from core.permissions import Capability, can
from core.scoping import CompanyScopedMixin

from .models import Device, RawEvent
from .serializers import DeviceSerializer

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def ingest_hikvision(request: HttpRequest, token: str) -> HttpResponse:
    """Store the body as received and answer at once. Nothing is parsed here (spec 4.1).

    The token in the URL is the terminal's only credential. An unknown or switched-off
    device gets the same 404, so a guess learns nothing.
    """
    if settings.INGEST_REQUIRE_HTTPS and not request.is_secure():
        return HttpResponseForbidden("HTTPS only")
    device = Device.find_by_token(token)
    if device is None or not device.is_active:
        return HttpResponse(status=404)
    # Read the stream ourselves: request.body would apply the site-wide form limit (2.5 MB),
    # which a body with a face image can exceed. One more byte tells "at the limit" from over it.
    # A chunked push has no Content-Length, which Django reads as an empty body: take the
    # server's own input stream then, so the event is not stored empty and answered 200.
    chunked = "chunked" in request.headers.get("Transfer-Encoding", "").lower()
    stream = request.META["wsgi.input"] if chunked else request
    body = stream.read(settings.INGEST_MAX_BODY_BYTES + 1)
    if len(body) > settings.INGEST_MAX_BODY_BYTES:
        return HttpResponse(status=413)
    RawEvent.objects.create(
        company_id=device.company_id,
        device=device,
        received_via=RawEvent.Via.PUSH,
        content_type=request.headers.get("Content-Type", "")[:255],
        body=body,
    )
    Device.objects.filter(pk=device.pk).update(last_event_at=timezone.now())
    return JsonResponse({})


class DeviceViewSet(CompanyScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """Health of each terminal, for the admin. Devices are made and rotated in the admin."""

    permission_classes = (IsAuthenticated, can(Capability.MANAGE_SYSTEM))
    serializer_class = DeviceSerializer
    # A few terminals by nature: never paged.
    pagination_class = None
    queryset = Device.objects.all()

    def get_queryset(self):
        # "Today" is the company's local day, like every other day boundary (spec section 2).
        company = self.request.user.company
        now = timezone.now().astimezone(company.tz)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return (
            super()
            .get_queryset()
            .annotate(
                events_total=Count("raw_events"),
                events_today=Count("raw_events", filter=Q(raw_events__received_at__gte=start)),
            )
        )
