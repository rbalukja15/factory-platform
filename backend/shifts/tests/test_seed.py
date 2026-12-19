"""The factory's starting settings, loaded once per company (M1-5)."""

import datetime
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from core.models import AuditLog
from shifts.models import DetectionSettings, ShiftTemplate
from shifts.seed import RETIRE_REASON
from timesheets.models import Holiday

pytestmark = pytest.mark.django_db


def run(*args) -> str:
    out = StringIO()
    call_command("seed_company_settings", *args, stdout=out)
    return out.getvalue()


def test_seeds_the_three_shifts_the_tolerances_and_the_holidays(company_a):
    assert "Added" in run(str(company_a.pk), "--year", "2027")

    shifts = {t.code: (t.start_time, t.end_time) for t in ShiftTemplate.objects.all()}
    assert shifts == {
        "M": (datetime.time(6), datetime.time(14)),
        "A": (datetime.time(14), datetime.time(22)),
        "N": (datetime.time(22), datetime.time(6)),
    }
    detection = DetectionSettings.objects.get()
    assert detection.dedupe_window_minutes == 3
    assert (
        detection.start_tolerance_before_minutes,
        detection.start_tolerance_after_minutes,
        detection.end_tolerance_before_minutes,
        detection.end_tolerance_after_minutes,
    ) == (15, 15, 15, 15)
    assert (detection.min_shift_minutes, detection.max_shift_minutes) == (120, 1020)
    assert detection.allow_doubles is True
    assert set(ShiftTemplate.objects.values_list("paid_minutes", flat=True)) == {480}
    days = set(Holiday.objects.values_list("date", flat=True))
    assert datetime.date(2027, 1, 1) in days
    assert datetime.date(2027, 5, 2) in days  # Orthodox Easter
    assert datetime.date(2027, 3, 9) in days  # Fitër Bajrami, Bank of Albania calendar
    assert datetime.date(2027, 5, 16) in days  # Kurban Bajrami
    assert datetime.date(2027, 3, 10) not in days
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


@pytest.mark.parametrize("year", ["1899", "2100", "0"])
def test_a_year_outside_1900_to_2099_is_refused(company_a, year):
    with pytest.raises(CommandError):
        run(str(company_a.pk), "--year", year)
    assert not Holiday.objects.filter(company=company_a).exists()


def test_the_default_years_come_from_the_companys_date(company_a, monkeypatch):
    monkeypatch.setattr(
        "shifts.management.commands.seed_company_settings.company_year", lambda c: 2040
    )
    run(str(company_a.pk))
    assert set(Holiday.objects.filter(company=company_a).values_list("date__year", flat=True)) == {
        2040,
        2041,
    }


def test_unknown_company_is_an_error():
    with pytest.raises(CommandError):
        run("00000000-0000-0000-0000-000000000000")


def test_rows_from_an_earlier_seed_are_left_as_they_are(company_a):
    ShiftTemplate.objects.create(
        company=company_a,
        code="D",
        name_sq="Ditë",
        start_time=datetime.time(7),
        end_time=datetime.time(15, 30),
        paid_minutes=510,
        effective_from=datetime.date(2026, 1, 1),
    )
    DetectionSettings.objects.create(company=company_a, effective_from=datetime.date(2026, 1, 1))
    Holiday.objects.create(company=company_a, date=datetime.date(2027, 3, 10), name="Fitër Bajrami")

    run(str(company_a.pk), "--year", "2027")

    # A corrected date is added next to the old row, which is for the admin to edit.
    eid = set(Holiday.objects.filter(name="Fitër Bajrami").values_list("date", flat=True))
    assert eid == {datetime.date(2027, 3, 9), datetime.date(2027, 3, 10)}

    assert ShiftTemplate.objects.get(code="D").paid_minutes == 510
    assert DetectionSettings.objects.get().start_tolerance_before_minutes == 30


def test_the_old_d_shift_is_switched_off_but_kept(company_a):
    old = ShiftTemplate.objects.create(
        company=company_a,
        code="D",
        name_sq="Ditë",
        start_time=datetime.time(7),
        end_time=datetime.time(15, 30),
        paid_minutes=510,
        effective_from=datetime.date(2026, 1, 1),
    )

    later = ShiftTemplate.objects.create(
        company=company_a,
        code="D",
        name_sq="Ditë",
        start_time=datetime.time(8),
        end_time=datetime.time(16),
        paid_minutes=480,
        effective_from=datetime.date(2026, 6, 1),
    )

    output = run(str(company_a.pk), "--year", "2027")

    assert "Switched off 2" in output
    assert (
        ShiftTemplate.objects.filter(
            company=company_a, code__in=["M", "A", "N"], is_active=True
        ).count()
        == 3
    )
    assert AuditLog.objects.get(action="update", object_id=str(old.pk)).reason == RETIRE_REASON
    old.refresh_from_db()
    later.refresh_from_db()
    assert later.is_active is False
    assert old.is_active is False
    assert old.paid_minutes == 510
    assert AuditLog.objects.filter(
        actor_label="seed_company_settings", action="update", object_id=str(old.pk)
    ).exists()

    run(str(company_a.pk), "--year", "2027")  # a second run changes nothing more
    assert AuditLog.objects.filter(action="update", object_id=str(old.pk)).count() == 1
