"""Public holidays: listed by year, edited by the admin with a reason (M1-5)."""

import datetime

import pytest
from rest_framework.test import APIClient

from core.models import AuditLog, Role
from timesheets.holidays import standard_holidays
from timesheets.models import Holiday

pytestmark = pytest.mark.django_db

URL = "/api/v1/holidays/"


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def admin(make_user):
    return client_for(make_user(Role.ADMIN))


@pytest.fixture
def make_holiday(company_a):
    def make(date=datetime.date(2027, 5, 1), name="Dita e Punëtorëve", **extra):
        extra.setdefault("company", company_a)
        return Holiday.objects.create(date=date, name=name, **extra)

    return make


class TestStandardHolidays:
    def test_easter_follows_both_calendars(self):
        names = {name: day for day, name in standard_holidays(2027)}
        assert names["Pashkët Katolike"] == datetime.date(2027, 3, 28)
        assert names["Pashkët Ortodokse"] == datetime.date(2027, 5, 2)
        names = {name: day for day, name in standard_holidays(2026)}
        assert names["Pashkët Katolike"] == datetime.date(2026, 4, 5)
        assert names["Pashkët Ortodokse"] == datetime.date(2026, 4, 12)

    def test_fixed_days_are_in_every_year(self):
        days = {d for d, _ in standard_holidays(2031)}
        assert datetime.date(2031, 1, 1) in days
        assert datetime.date(2031, 11, 28) in days
        assert datetime.date(2031, 12, 25) in days

    def test_a_year_is_sorted_and_has_no_duplicate_day(self):
        days = [d for d, _ in standard_holidays(2027)]
        assert days == sorted(days)
        assert len(days) == len(set(days))


class TestApi:
    def test_the_admin_and_office_read_but_only_the_admin_writes(self, make_user, make_holiday):
        make_holiday()
        for role in (Role.OWNER, Role.OFFICE, Role.SHIFT_LEADER, Role.ADMIN):
            client = client_for(make_user(role))
            assert client.get(URL).status_code == 200
            wrote = client.post(URL, {"date": "2027-06-01", "name": "x"}, format="json").status_code
            assert wrote == (201 if role == Role.ADMIN else 403), role

    def test_filters_by_year_and_orders_by_date(self, admin, make_holiday):
        make_holiday(datetime.date(2027, 12, 25), "Krishtlindjet")
        make_holiday(datetime.date(2027, 1, 1), "Viti i Ri")
        make_holiday(datetime.date(2028, 1, 1), "Viti i Ri")

        body = admin.get(URL + "?year=2027").json()

        assert [r["date"] for r in body] == ["2027-01-01", "2027-12-25"]

    @pytest.mark.parametrize("year", ["abc", "²", "٢٠٢٧", "99"])
    def test_a_bad_year_is_a_400(self, admin, year):
        # Superscripts and other scripts' digits pass str.isdigit() but not int().
        assert admin.get(URL + f"?year={year}").status_code == 400

    def test_adds_a_holiday_and_audits_it(self, admin):
        response = admin.post(
            URL, {"date": "2027-06-01", "name": "Ditë e veçantë", "reason": "Decree"}, format="json"
        )
        assert response.status_code == 201, response.content
        assert response.json()["is_paid"] is True
        entry = AuditLog.objects.get(object_id=response.json()["id"])
        assert (entry.action, entry.reason) == ("create", "Decree")

    def test_one_holiday_per_day(self, admin, make_holiday):
        make_holiday()
        response = admin.post(URL, {"date": "2027-05-01", "name": "Tjetër"}, format="json")
        assert response.status_code == 400
        assert "date" in response.json()

    def test_change_needs_a_reason_and_keeps_the_history(self, admin, make_holiday):
        holiday = make_holiday(datetime.date(2027, 3, 9), "Fitër Bajrami")
        url = f"{URL}{holiday.pk}/"

        assert admin.patch(url, {"date": "2027-03-10"}, format="json").status_code == 400
        response = admin.patch(
            url, {"date": "2027-03-10", "reason": "Moon sighted a day later"}, format="json"
        )

        assert response.status_code == 200, response.content
        holiday.refresh_from_db()
        assert holiday.date == datetime.date(2027, 3, 10)
        entry = AuditLog.objects.get(object_id=str(holiday.pk))
        assert entry.before == {"date": "2027-03-09"}
        assert entry.after == {"date": "2027-03-10"}

    def test_delete_needs_a_reason_and_is_audited(self, admin, make_holiday):
        holiday = make_holiday()
        url = f"{URL}{holiday.pk}/"

        assert admin.delete(url).status_code == 400
        assert Holiday.objects.count() == 1
        assert admin.delete(url + "?reason=Not%20a%20holiday%20any%20more").status_code == 204

        assert Holiday.objects.count() == 0
        entry = AuditLog.objects.get(object_id=str(holiday.pk))
        assert (entry.action, entry.reason) == ("delete", "Not a holiday any more")
        assert entry.after is None

    def test_other_companies_holidays_are_invisible(self, admin, make_holiday, company_b):
        holiday = make_holiday(company=company_b)
        assert admin.get(URL).json() == []
        assert admin.delete(f"{URL}{holiday.pk}/?reason=x").status_code == 404
