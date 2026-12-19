"""The factory's starting settings, loaded once per company (M1-5)."""

import datetime
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from core.models import AuditLog
from shifts.models import DetectionSettings, ShiftTemplate
from timesheets.models import Holiday

pytestmark = pytest.mark.django_db


def run(*args) -> str:
    out = StringIO()
    call_command("seed_company_settings", *args, stdout=out)
    return out.getvalue()


def test_seeds_the_four_shifts_the_tolerances_and_the_holidays(company_a):
    run(str(company_a.pk), "--year", "2027")

    shifts = {t.code: (t.start_time, t.end_time) for t in ShiftTemplate.objects.all()}
    assert shifts == {
        "M": (datetime.time(6), datetime.time(14)),
        "A": (datetime.time(14), datetime.time(22)),
        "N": (datetime.time(22), datetime.time(6)),
        "D": (datetime.time(7), datetime.time(15, 30)),
    }
    assert DetectionSettings.objects.get().dedupe_window_minutes == 3
    days = set(Holiday.objects.values_list("date", flat=True))
    assert datetime.date(2027, 1, 1) in days
    assert datetime.date(2027, 5, 2) in days  # Orthodox Easter
    assert all(day.year == 2027 for day in days)
    assert AuditLog.objects.filter(actor_label="seed_company_settings").count() >= 6


def test_running_it_twice_changes_nothing(company_a):
    run(str(company_a.pk), "--year", "2027")
    counts = (ShiftTemplate.objects.count(), Holiday.objects.count(), AuditLog.objects.count())

    output = run(str(company_a.pk), "--year", "2027")

    assert (
        ShiftTemplate.objects.count(),
        Holiday.objects.count(),
        AuditLog.objects.count(),
    ) == counts
    assert "nothing to add" in output.lower()


def test_a_holiday_the_admin_moved_is_not_put_back(company_a):
    run(str(company_a.pk), "--year", "2027")
    Holiday.objects.filter(name="Viti i Ri").update(is_paid=False)
    run(str(company_a.pk), "--year", "2027")
    assert Holiday.objects.get(name="Viti i Ri").is_paid is False


def test_other_companies_are_left_alone(company_a, company_b):
    run(str(company_a.pk), "--year", "2027")
    assert not ShiftTemplate.objects.filter(company=company_b).exists()


def test_unknown_company_is_an_error():
    with pytest.raises(CommandError):
        run("00000000-0000-0000-0000-000000000000")
