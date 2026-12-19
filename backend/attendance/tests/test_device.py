"""Devices: hashed ingest token, shown once in the admin; health numbers (M2-1)."""

import datetime
from unittest import mock

import pytest
from django.db.models import QuerySet
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from attendance.models import Device, RawEvent
from core.models import AuditLog, Role

pytestmark = pytest.mark.django_db


def backdate(event: RawEvent, when: datetime.datetime) -> None:
    # Test set-up only: goes around the queryset that refuses updates.
    QuerySet.update(RawEvent.objects.filter(pk=event.pk), received_at=when)


def test_the_token_is_long_random_and_only_its_hash_is_stored(company_a) -> None:
    first, second = Device(company=company_a, name="A"), Device(company=company_a, name="B")
    token_a, token_b = first.rotate_token(), second.rotate_token()
    assert len(token_a) >= 43  # 32 random bytes, urlsafe
    assert token_a != token_b
    first.save()
    first.refresh_from_db()
    assert token_a not in (first.token_hash, str(first.__dict__))
    assert Device.find_by_token(token_a) == first
    assert Device.find_by_token(token_b) is None
    assert Device.find_by_token("") is None


def test_rotating_stops_the_old_token(company_a) -> None:
    device = Device(company=company_a, name="A")
    old = device.rotate_token()
    device.save()
    new = device.rotate_token()
    device.save()
    assert Device.find_by_token(old) is None
    assert Device.find_by_token(new) == device


class TestAdmin:
    def add(self, admin_client, company, **extra):
        return admin_client.post(
            reverse("admin:attendance_device_add"),
            {
                "company": str(company.pk),
                "name": "Hyrja",
                "model": "DS-K1T",
                "serial": "",
                "lan_address": "",
                "is_active": "on",
                "audit_reason": "New terminal",
                **extra,
            },
            follow=True,
        )

    def test_creating_a_device_shows_the_ingest_url_once(self, admin_client, company_a) -> None:
        response = self.add(admin_client, company_a)
        device = Device.objects.get()
        shown = response.context["messages"]
        text = " ".join(str(m) for m in shown)
        assert "/api/ingest/hikvision/" in text
        token = text.split("/api/ingest/hikvision/")[1].split("/")[0]
        assert Device.find_by_token(token) == device
        # Opening the device again does not show it.
        page = admin_client.get(reverse("admin:attendance_device_change", args=[device.pk]))
        assert token.encode() not in page.content
        assert device.token_hash.encode() not in page.content

    def test_rotating_from_the_admin_shows_the_new_url_once(self, admin_client, company_a) -> None:
        self.add(admin_client, company_a)
        device = Device.objects.get()
        old_hash = device.token_hash
        response = admin_client.post(
            reverse("admin:attendance_device_change", args=[device.pk]),
            {
                "company": str(company_a.pk),
                "name": "Hyrja",
                "model": "DS-K1T",
                "serial": "",
                "lan_address": "",
                "is_active": "on",
                "rotate_token": "on",
                "audit_reason": "Token leaked",
            },
            follow=True,
        )
        device.refresh_from_db()
        assert device.token_hash != old_hash
        assert "/api/ingest/hikvision/" in " ".join(str(m) for m in response.context["messages"])

    def test_rotating_alone_is_audited_with_the_reason(self, admin_client, company_a) -> None:
        self.add(admin_client, company_a)
        device = Device.objects.get()
        before = AuditLog.objects.count()
        admin_client.post(
            reverse("admin:attendance_device_change", args=[device.pk]),
            {
                "company": str(company_a.pk),
                "name": "Hyrja",
                "model": "DS-K1T",
                "serial": "",
                "lan_address": "",
                "is_active": "on",
                "rotate_token": "on",
                "audit_reason": "Token leaked",
            },
        )
        assert AuditLog.objects.count() == before + 1
        entry = AuditLog.objects.latest("created_at")
        assert entry.reason == "Token leaked"
        assert entry.after is not None
        assert set(entry.after) == {"token_rotated_at"}
        assert "token_hash" not in entry.after

    def test_the_audit_log_never_holds_the_token_hash(self, admin_client, company_a) -> None:
        self.add(admin_client, company_a)
        entry = AuditLog.objects.get()
        assert entry.after is not None
        assert "token_hash" not in entry.after
        assert entry.reason == "New terminal"


class TestHealth:
    def test_counts_raw_events_per_company_day(self, make_user, company_a, company_b) -> None:
        client = APIClient()
        client.force_authenticate(make_user(Role.ADMIN))
        dev = Device(company=company_a, name="Hyrja")
        dev.rotate_token()
        dev.save()
        other = Device(company=company_b, name="Tjetra")
        other.rotate_token()
        other.save()
        now = timezone.now()
        for _ in range(3):
            RawEvent.objects.create(company=company_a, device=dev, body=b"{}")
        yesterday = RawEvent.objects.create(company=company_a, device=dev, body=b"{}")
        backdate(yesterday, now - datetime.timedelta(days=2))
        RawEvent.objects.create(company=company_b, device=other, body=b"{}")

        response = client.get(reverse("device-list"))
        assert response.status_code == 200
        rows = response.json()
        assert [r["name"] for r in rows] == ["Hyrja"]
        assert rows[0]["events_today"] == 3
        assert rows[0]["events_total"] == 4
        assert "token_hash" not in rows[0]


def test_events_today_uses_the_companys_local_day(make_user, company_a) -> None:
    # 23:30 UTC on the 18th is 00:30 on the 19th in Tirane (UTC+1), so it counts as today.
    client = APIClient()
    client.force_authenticate(make_user(Role.ADMIN))
    dev = Device(company=company_a, name="Hyrja")
    dev.rotate_token()
    dev.save()
    early = RawEvent.objects.create(company=company_a, device=dev, body=b"{}")
    before_midnight = RawEvent.objects.create(company=company_a, device=dev, body=b"{}")
    utc = datetime.UTC
    backdate(early, datetime.datetime(2026, 12, 18, 23, 30, tzinfo=utc))
    backdate(before_midnight, datetime.datetime(2026, 12, 18, 22, 30, tzinfo=utc))
    now = datetime.datetime(2026, 12, 19, 8, 0, tzinfo=utc)
    with mock.patch("attendance.views.timezone.now", return_value=now):
        rows = client.get(reverse("device-list")).json()
    assert rows[0]["events_today"] == 1
    assert rows[0]["events_total"] == 2
