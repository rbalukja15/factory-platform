"""The starting settings of a company: the four shifts, detection tolerances, holidays.

Every value is a placeholder until the factory answers (roadmap M1-6). Safe to run
again: anything that already exists, edited or not, is left as it is. Each row added
is written to the audit log by the caller named in `actor`.
"""

import datetime

from django.db import transaction

from core import audit
from core.models import Company
from timesheets.holidays import standard_holidays
from timesheets.models import Holiday

from .models import DetectionSettings, ShiftTemplate

# In force from the start of the year the factory begins to count, so that the
# December dry run and January both find them.
SEED_EFFECTIVE_FROM = datetime.date(2026, 1, 1)

TEMPLATES = (
    # code, name (sq), name (en), start, end, paid minutes
    ("M", "Mëngjes", "Morning", datetime.time(6), datetime.time(14), 480),
    ("A", "Pasdite", "Afternoon", datetime.time(14), datetime.time(22), 480),
    ("N", "Natë", "Night", datetime.time(22), datetime.time(6), 480),
    ("D", "Ditë", "Day", datetime.time(7), datetime.time(15, 30), 510),
)

REASON = "Starting settings"


def _add(actor: str, obj) -> None:
    obj.save()
    audit.record(actor, audit.AuditAction.CREATE, obj, after=audit.snapshot(obj), reason=REASON)


@transaction.atomic
def seed_company(company: Company, years: list[int], actor: str) -> int:
    """Add what is missing for `company`; returns how many rows were added."""
    added = 0
    for code, name_sq, name_en, start, end, paid in TEMPLATES:
        if not ShiftTemplate.objects.filter(company=company, code=code).exists():
            _add(
                actor,
                ShiftTemplate(
                    company=company,
                    code=code,
                    name_sq=name_sq,
                    name_en=name_en,
                    start_time=start,
                    end_time=end,
                    paid_minutes=paid,
                    effective_from=SEED_EFFECTIVE_FROM,
                ),
            )
            added += 1
    if not DetectionSettings.objects.filter(company=company).exists():
        _add(actor, DetectionSettings(company=company, effective_from=SEED_EFFECTIVE_FROM))
        added += 1
    for year in years:
        have = set(
            Holiday.objects.filter(company=company, date__year=year).values_list("date", flat=True)
        )
        for day, name in standard_holidays(year):
            if day not in have:
                _add(actor, Holiday(company=company, date=day, name=name))
                added += 1
    return added
