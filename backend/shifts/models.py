"""Shift settings that change over time (spec section 3.4).

Both models are *versions*: a change adds a row that takes effect from a chosen
day, and the older rows stay, so a past month can still be worked out with the
rules that applied then. A version is in force from its `effective_from` until
the day before the next version of the same thing starts; that end date is
worked out, not stored, so versions can never leave a gap or overlap.
"""

import datetime

from django.core.validators import MaxValueValidator, RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import CompanyScopedModel

MINUTES_PER_DAY = 24 * 60


def shift_minutes(start: datetime.time, end: datetime.time) -> int:
    """Length of a shift in minutes; one that ends at or before its start crosses midnight."""
    start_m = start.hour * 60 + start.minute
    end_m = end.hour * 60 + end.minute
    return (end_m - start_m) % MINUTES_PER_DAY or MINUTES_PER_DAY


class ShiftTemplate(CompanyScopedModel):
    """One version of a named shift (M, A, N, D): when it starts and ends and what is paid."""

    code = models.CharField(
        _("code"),
        max_length=8,
        validators=[RegexValidator(r"^[A-Z0-9]+$", _("Capital letters and digits only."))],
    )
    name_sq = models.CharField(_("name (Albanian)"), max_length=64)
    name_en = models.CharField(_("name (English)"), max_length=64, blank=True)
    # Local times of the company's time zone (spec section 2).
    start_time = models.TimeField(_("starts"))
    end_time = models.TimeField(_("ends"))
    paid_minutes = models.PositiveSmallIntegerField(
        _("paid minutes"),
        validators=[MaxValueValidator(MINUTES_PER_DAY)],
        help_text=_("What the shift pays, breaks taken off."),
    )
    # False hides the shift from new work without touching the past.
    is_active = models.BooleanField(_("in use"), default=True)
    effective_from = models.DateField(_("effective from"))

    class Meta:
        verbose_name = _("shift template")
        verbose_name_plural = _("shift templates")
        ordering = ("code", "effective_from")
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=("company", "code", "effective_from"),
                name="shifts_template_version_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} from {self.effective_from}"

    @property
    def crosses_midnight(self) -> bool:
        return self.end_time <= self.start_time

    @property
    def duration_minutes(self) -> int:
        return shift_minutes(self.start_time, self.end_time)


class DetectionSettings(CompanyScopedModel):
    """One version of the numbers shift detection uses (spec section 3.4), all in minutes.

    The defaults for the tolerances are placeholders until the factory answers
    (roadmap M1-6).
    """

    effective_from = models.DateField(_("effective from"))
    # Punches closer than this are one scan.
    dedupe_window_minutes = models.PositiveSmallIntegerField(_("duplicate scan window"), default=3)
    # A punch this close to a template's start or end snaps to it.
    start_tolerance_before_minutes = models.PositiveSmallIntegerField(default=30)
    start_tolerance_after_minutes = models.PositiveSmallIntegerField(default=30)
    end_tolerance_before_minutes = models.PositiveSmallIntegerField(default=30)
    end_tolerance_after_minutes = models.PositiveSmallIntegerField(default=30)
    # A pair of punches outside these lengths is not a shift.
    min_shift_minutes = models.PositiveSmallIntegerField(default=2 * 60)
    max_shift_minutes = models.PositiveSmallIntegerField(default=17 * 60)
    allow_doubles = models.BooleanField(_("allow double shifts"), default=True)
    use_104_as_fallback = models.BooleanField(_("use code 104 when 75 is missing"), default=True)

    class Meta:
        verbose_name = _("detection settings")
        verbose_name_plural = _("detection settings")
        ordering = ("effective_from",)
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=("company", "effective_from"), name="shifts_detection_version_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"Detection from {self.effective_from}"
