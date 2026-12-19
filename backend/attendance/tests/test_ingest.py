"""The raw ingest endpoint stores every body exactly as received (M2-3a)."""

import pytest
from django.test import Client
from django.test.utils import override_settings
from django.urls import reverse

from attendance.models import Device, RawEvent

pytestmark = pytest.mark.django_db


@pytest.fixture
def device(company_a) -> tuple[Device, str]:
    device = Device(company=company_a, name="Hyrja")
    token = device.rotate_token()
    device.save()
    return device, token


def url(token: str) -> str:
    return reverse("ingest-hikvision", args=[token])


@pytest.fixture(autouse=True)
def _https():
    with override_settings(INGEST_REQUIRE_HTTPS=True):
        yield


def post(token: str, body: bytes, content_type: str = "application/json", **extra):
    return Client().post(url(token), data=body, content_type=content_type, secure=True, **extra)


def test_the_body_is_stored_exactly_as_received(device) -> None:
    dev, token = device
    body = b'{"AccessControllerEvent": {"employeeNoString": "7"}}\r\n'
    response = post(token, body)
    assert response.status_code == 200
    event = RawEvent.objects.get()
    assert bytes(event.body) == body
    assert event.content_type == "application/json"
    assert event.device == dev
    assert event.company == dev.company
    assert event.received_via == "push"


def test_malformed_and_binary_bodies_are_kept(device) -> None:
    _, token = device
    for body in (b"{not json", b"\xff\xfe\x00binary", b""):
        assert post(token, body, "multipart/form-data; boundary=x").status_code == 200
    assert sorted(bytes(e.body) for e in RawEvent.objects.all()) == sorted(
        [b"{not json", b"\xff\xfe\x00binary", b""]
    )


def test_a_push_moves_last_event_at(device) -> None:
    dev, token = device
    assert dev.last_event_at is None
    post(token, b"{}")
    dev.refresh_from_db()
    assert dev.last_event_at is not None


def test_unknown_token_is_404_and_stores_nothing(device) -> None:
    assert post("x" * 43, b"{}").status_code == 404
    assert RawEvent.objects.count() == 0


def test_a_switched_off_device_is_404(device) -> None:
    dev, token = device
    dev.is_active = False
    dev.save()
    assert post(token, b"{}").status_code == 404
    assert RawEvent.objects.count() == 0


def test_plain_http_is_refused_and_stores_nothing(device) -> None:
    _, token = device
    response = Client().post(url(token), data=b"{}", content_type="application/json")
    assert response.status_code == 403
    assert RawEvent.objects.count() == 0


def test_behind_the_proxy_https_is_read_from_the_forwarded_header(device) -> None:
    # Production sets SECURE_PROXY_SSL_HEADER; request.is_secure() honours it.
    _, token = device
    with override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https")):
        response = Client().post(
            url(token), data=b"{}", content_type="application/json", HTTP_X_FORWARDED_PROTO="https"
        )
    assert response.status_code == 200


def test_http_is_allowed_only_when_the_setting_is_off(device) -> None:
    _, token = device
    with override_settings(INGEST_REQUIRE_HTTPS=False):
        assert (
            Client().post(url(token), data=b"{}", content_type="application/json").status_code
            == 200
        )


def test_only_post_is_accepted(device) -> None:
    _, token = device
    assert Client().get(url(token), secure=True).status_code == 405


def test_no_csrf_or_session_is_needed(device) -> None:
    _, token = device
    client = Client(enforce_csrf_checks=True)
    response = client.post(url(token), data=b"{}", content_type="application/json", secure=True)
    assert response.status_code == 200


def test_a_raw_event_cannot_be_edited(device) -> None:
    _, token = device
    post(token, b"{}")
    event = RawEvent.objects.get()
    event.body = b"changed"
    with pytest.raises(ValueError, match="never edited"):
        event.save()
    assert bytes(RawEvent.objects.get().body) == b"{}"


def test_a_body_over_the_limit_is_refused_with_413_and_not_stored(device) -> None:
    _, token = device
    with override_settings(INGEST_MAX_BODY_BYTES=100):
        assert post(token, b"x" * 100).status_code == 200
        assert post(token, b"x" * 101).status_code == 413
    assert RawEvent.objects.count() == 1


def test_a_big_body_under_the_ingest_limit_is_stored_whatever_the_site_wide_limit(device) -> None:
    # Face images make some events larger than Django's default 2.5 MB form limit.
    _, token = device
    body = b"x" * (3 * 1024 * 1024)
    assert post(token, body).status_code == 200
    assert len(bytes(RawEvent.objects.get().body)) == len(body)


def test_no_log_line_keeps_the_token(device, caplog) -> None:
    dev, token = device
    dev.is_active = False
    dev.save()
    with caplog.at_level("DEBUG"):
        assert post(token, b"{}").status_code == 404
        assert post("y" * 43, b"{}").status_code == 404
    lines = [r.getMessage() for r in caplog.records if r.name == "django.request"]
    assert lines  # Django did log the 404s
    assert all("/api/ingest/hikvision/REDACTED/" in line for line in lines)
    assert token not in caplog.text


def test_no_queryset_path_edits_or_deletes_a_raw_event(device) -> None:
    _, token = device
    post(token, b"{}")
    events = RawEvent.objects.all()
    with pytest.raises(ValueError, match="never edited"):
        events.update(body=b"changed")
    with pytest.raises(ValueError, match="never edited"):
        events.bulk_update(list(events), ["body"])
    with pytest.raises(ValueError, match="never deleted"):
        events.delete()
    with pytest.raises(ValueError, match="never deleted"):
        events.get().delete()
    assert [bytes(e.body) for e in RawEvent.objects.all()] == [b"{}"]


def test_the_console_handler_redacts_every_logger() -> None:
    import logging
    import typing

    from django.conf import settings

    handlers = typing.cast(dict, settings.LOGGING)["handlers"]
    assert "redact_ingest_token" in handlers["console"]["filters"]
    record = logging.LogRecord(
        "django.security",
        logging.WARNING,
        "x",
        1,
        "Bad: %s",
        ("/api/ingest/hikvision/abc123/",),
        None,
    )
    from attendance.logfilters import RedactIngestToken

    RedactIngestToken().filter(record)
    assert record.getMessage() == "Bad: /api/ingest/hikvision/REDACTED/"


def test_a_chunked_body_without_content_length_is_stored_whole(device) -> None:
    import io

    from django.test import RequestFactory

    from attendance.views import ingest_hikvision

    _, token = device
    request = RequestFactory().post("/x", data=b"", content_type="application/json", secure=True)
    request.META.pop("CONTENT_LENGTH", None)
    request.META["HTTP_TRANSFER_ENCODING"] = "chunked"
    request.META["wsgi.input"] = io.BytesIO(b'{"a": 1}')
    response = ingest_hikvision(request, token)
    assert response.status_code == 200
    assert bytes(RawEvent.objects.get().body) == b'{"a": 1}'
