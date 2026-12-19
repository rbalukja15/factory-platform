"""Public holidays (spec section 3.5)."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import CompanyScopedModel


class Holiday(CompanyScopedModel):
    """A day the factory counts as a public holiday. One per company and day."""

    date = models.DateField(_("date"))
    name = models.CharField(_("name"), max_length=100)
    # Whether it is paid even when nobody works; pay rules read this (phase 1, step 6).
    is_paid = models.BooleanField(_("paid"), default=True)

    class Meta:
        verbose_name = _("holiday")
        verbose_name_plural = _("holidays")
        ordering = ("date",)
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=("company", "date"), name="timesheets_holiday_date_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.name}"
