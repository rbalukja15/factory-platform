"""Shift templates and detection settings: versions with effective dates (M1-5)."""

import datetime

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import AuditLog, Role
from shifts.models import DetectionSettings, ShiftTemplate

pytestmark = pytest.mark.django_db

TEMPLATES = "/api/v1/settings/shift-templates/"
DETECTION = "/api/v1/settings/detection/"

TODAY = timezone.localdate()
PAST = TODAY - datetime.timedelta(days=30)
FUTURE = TODAY + datetime.timedelta(days=30)


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def admin(make_user):
    return client_for(make_user(Role.ADMIN))


@pytest.fixture
def make_template(company_a):
    def make(code="M", effective_from=PAST, **extra):
        values = {
            "company": company_a,
            "code": code,
            "name_sq": "Mëngjes",
            "start_time": datetime.time(6),
            "end_time": datetime.time(14),
            "paid_minutes": 480,
            "effective_from": effective_from,
        }
        return ShiftTemplate.objects.create(**{**values, **extra})

    return make


@pytest.fixture
def make_detection(company_a):
    def make(effective_from=PAST, **extra):
        return DetectionSettings.objects.create(
            company=company_a, effective_from=effective_from, **extra
        )

    return make


def template_body(**extra):
    return {
        "code": "M",
        "name_sq": "Mëngjes",
        "name_en": "Morning",
        "start_time": "06:00",
        "end_time": "14:00",
        "paid_minutes": 480,
        "is_active": True,
        "effective_from": FUTURE.isoformat(),
        **extra,
    }


class TestWho:
    @pytest.mark.parametrize("role", [Role.OWNER, Role.OFFICE, Role.SHIFT_LEADER])
    @pytest.mark.parametrize("url", [TEMPLATES, DETECTION])
    def test_only_the_admin_reads_or_writes(self, make_user, url, role):
        client = client_for(make_user(role))
        assert client.get(url).status_code == 403
        assert client.post(url, {}, format="json").status_code == 403

    def test_signed_out_gets_nothing(self):
        assert APIClient().get(TEMPLATES).status_code in (401, 403)


class TestShiftTemplateVersions:
    def test_lists_every_version_with_the_day_each_one_ends(self, admin, make_template):
        make_template("M", PAST)
        make_template("M", FUTURE, start_time=datetime.time(7))
        make_template("A", PAST, start_time=datetime.time(14), end_time=datetime.time(22))

        body = admin.get(TEMPLATES).json()

        rows = [(r["code"], r["effective_from"], r["effective_to"]) for r in body]
        assert rows == [
            ("A", PAST.isoformat(), None),
            ("M", PAST.isoformat(), (FUTURE - datetime.timedelta(days=1)).isoformat()),
            ("M", FUTURE.isoformat(), None),
        ]

    def test_a_new_version_keeps_the_old_one_and_is_audited(self, admin, make_template):
        old = make_template("M", PAST)

        response = admin.post(
            TEMPLATES,
            template_body(start_time="07:00", end_time="15:00", reason="New contract"),
            format="json",
        )

        assert response.status_code == 201, response.content
        assert response.json()["effective_to"] is None
        assert ShiftTemplate.objects.filter(code="M").count() == 2
        old.refresh_from_db()
        assert old.start_time == datetime.time(6)  # untouched
        entry = AuditLog.objects.get(object_id=response.json()["id"])
        assert (entry.action, entry.reason) == ("create", "New contract")

    def test_a_reason_is_optional_when_adding(self, admin):
        assert admin.post(TEMPLATES, template_body(), format="json").status_code == 201
        assert AuditLog.objects.get().reason

    def test_two_versions_cannot_start_on_the_same_day(self, admin, make_template):
        make_template("M", FUTURE)
        response = admin.post(TEMPLATES, template_body(), format="json")
        assert response.status_code == 400
        assert "effective_from" in response.json()

    def test_a_version_from_the_past_is_allowed(self, admin):
        # The factory's answers (M1-6) may be effective from January.
        body = template_body(effective_from=PAST.isoformat())
        assert admin.post(TEMPLATES, body, format="json").status_code == 201

    def test_shift_that_crosses_midnight_is_flagged(self, admin):
        body = template_body(code="N", start_time="22:00", end_time="06:00")
        assert admin.post(TEMPLATES, body, format="json").json()["crosses_midnight"] is True

    @pytest.mark.parametrize(
        ("change", "field"),
        [
            ({"end_time": "06:00"}, "end_time"),  # no length
            ({"paid_minutes": 600}, "paid_minutes"),  # more paid than the shift
            ({"code": "m 1"}, "code"),
            ({"name_sq": " "}, "name_sq"),
        ],
    )
    def test_invalid_values_name_their_field(self, admin, change, field):
        response = admin.post(TEMPLATES, template_body(**change), format="json")
        assert response.status_code == 400
        assert field in response.json()

    def test_code_is_stored_in_capitals(self, admin):
        response = admin.post(TEMPLATES, template_body(code="d"), format="json")
        assert response.json()["code"] == "D"

    def test_a_future_version_can_be_corrected_with_a_reason(self, admin, make_template):
        version = make_template("M", FUTURE)

        response = admin.patch(
            f"{TEMPLATES}{version.pk}/",
            {"start_time": "07:00", "end_time": "15:00", "reason": "Typo"},
            format="json",
        )

        assert response.status_code == 200, response.content
        version.refresh_from_db()
        assert version.start_time == datetime.time(7)
        entry = AuditLog.objects.get(object_id=str(version.pk))
        assert (entry.action, entry.reason) == ("update", "Typo")
        assert entry.before == {"start_time": "06:00:00", "end_time": "14:00:00"}

    def test_a_correction_needs_a_reason(self, admin, make_template):
        version = make_template("M", FUTURE)
        response = admin.patch(f"{TEMPLATES}{version.pk}/", {"paid_minutes": 450}, format="json")
        assert response.status_code == 400
        assert "reason" in response.json()

    def test_a_version_in_force_cannot_be_edited(self, admin, make_template):
        version = make_template("M", PAST)
        response = admin.patch(
            f"{TEMPLATES}{version.pk}/", {"paid_minutes": 450, "reason": "x"}, format="json"
        )
        assert response.status_code == 400
        assert "effective_from" in response.json()
        version.refresh_from_db()
        assert version.paid_minutes == 480

    def test_a_future_version_cannot_be_moved_into_the_past(self, admin, make_template):
        version = make_template("M", FUTURE)
        response = admin.patch(
            f"{TEMPLATES}{version.pk}/",
            {"effective_from": PAST.isoformat(), "reason": "x"},
            format="json",
        )
        assert response.status_code == 400

    def test_the_code_of_a_version_cannot_change(self, admin, make_template):
        version = make_template("M", FUTURE)
        response = admin.patch(
            f"{TEMPLATES}{version.pk}/", {"code": "A", "reason": "x"}, format="json"
        )
        assert response.status_code == 200
        version.refresh_from_db()
        assert version.code == "M"

    def test_no_delete_and_no_put(self, admin, make_template):
        version = make_template("M", FUTURE)
        assert admin.delete(f"{TEMPLATES}{version.pk}/").status_code == 405
        assert (
            admin.put(f"{TEMPLATES}{version.pk}/", template_body(), format="json").status_code
            == 405
        )

    def test_other_companies_versions_are_invisible(self, admin, make_template, company_b):
        make_template("M", PAST, company=company_b)
        assert admin.get(TEMPLATES).json() == []


class TestDetectionVersions:
    def test_a_new_version_keeps_the_old_one(self, admin, make_detection):
        old = make_detection(PAST)

        response = admin.post(
            DETECTION,
            {"effective_from": FUTURE.isoformat(), "start_tolerance_before_minutes": 45},
            format="json",
        )

        assert response.status_code == 201, response.content
        assert response.json()["start_tolerance_before_minutes"] == 45
        # What was not sent takes the default.
        assert response.json()["dedupe_window_minutes"] == 3
        assert DetectionSettings.objects.count() == 2
        old.refresh_from_db()
        assert old.start_tolerance_before_minutes != 45

    def test_lists_versions_oldest_first_with_end_dates(self, admin, make_detection):
        make_detection(FUTURE)
        make_detection(PAST)
        rows = admin.get(DETECTION).json()
        assert [r["effective_from"] for r in rows] == [PAST.isoformat(), FUTURE.isoformat()]
        assert rows[0]["effective_to"] == (FUTURE - datetime.timedelta(days=1)).isoformat()

    @pytest.mark.parametrize(
        ("change", "field"),
        [
            ({"min_shift_minutes": 1200, "max_shift_minutes": 600}, "max_shift_minutes"),
            ({"start_tolerance_before_minutes": -1}, "start_tolerance_before_minutes"),
            ({"end_tolerance_after_minutes": 10000}, "end_tolerance_after_minutes"),
            ({"effective_from": None}, "effective_from"),
        ],
    )
    def test_invalid_values_name_their_field(self, admin, change, field):
        body = {"effective_from": FUTURE.isoformat(), **change}
        response = admin.post(DETECTION, body, format="json")
        assert response.status_code == 400
        assert field in response.json()

    def test_a_shift_cannot_be_longer_than_a_day(self, admin, make_detection):
        response = admin.post(
            DETECTION,
            {"effective_from": FUTURE.isoformat(), "max_shift_minutes": 1441},
            format="json",
        )
        assert response.status_code == 400
        assert "max_shift_minutes" in response.json()

    def test_a_version_that_started_meanwhile_is_not_changed(
        self, admin, make_template, monkeypatch
    ):
        # The check before the lock saw a future version; by the time the row is locked
        # another request has moved today past it.
        version = make_template("M", FUTURE)
        monkeypatch.setattr("shifts.views.company_today", lambda user: FUTURE)
        response = admin.patch(
            f"{TEMPLATES}{version.pk}/", {"paid_minutes": 450, "reason": "x"}, format="json"
        )
        assert response.status_code == 400
        assert "effective_from" in response.json()
        version.refresh_from_db()
        assert version.paid_minutes == 480

    def test_same_day_twice_is_refused(self, admin, make_detection):
        make_detection(FUTURE)
        response = admin.post(DETECTION, {"effective_from": FUTURE.isoformat()}, format="json")
        assert response.status_code == 400

    def test_a_future_version_can_be_corrected(self, admin, make_detection):
        version = make_detection(FUTURE)
        response = admin.patch(
            f"{DETECTION}{version.pk}/",
            {"allow_doubles": False, "reason": "Doubles are not allowed"},
            format="json",
        )
        assert response.status_code == 200
        version.refresh_from_db()
        assert version.allow_doubles is False

    def test_a_correction_must_keep_min_below_max(self, admin, make_detection):
        # Only one of the two is sent: the check uses the stored other one.
        version = make_detection(FUTURE)
        response = admin.patch(
            f"{DETECTION}{version.pk}/",
            {"min_shift_minutes": version.max_shift_minutes + 1, "reason": "x"},
            format="json",
        )
        assert response.status_code == 400
        assert "max_shift_minutes" in response.json()
