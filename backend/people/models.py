from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from core.models import CompanyScopedModel

StrOrPromise = str | Promise


class EmployeeStatus(models.TextChoices):
    ACTIVE = "active", _("active")
    # Still employed but not expected at work for a while (long sick leave, seasonal).
    INACTIVE = "inactive", _("inactive")
    LEFT = "left", _("left")


def check_status_dates(status, hire_date, leave_date) -> dict[str, StrOrPromise]:
    """Rules shared by the model, the API and the CSV import. Empty when all is well."""
    errors: dict[str, StrOrPromise] = {}
    if hire_date and leave_date and leave_date < hire_date:
        errors["leave_date"] = _("The leave date is before the hire date.")
    if status == EmployeeStatus.LEFT and not leave_date:
        errors["leave_date"] = _("Someone who has left needs a leave date.")
    if status != EmployeeStatus.LEFT and leave_date:
        # Back to work (a rehire, or a mistake): the old leave date goes.
        errors["leave_date"] = _("Only someone who has left has a leave date.")
    return errors


class Employee(CompanyScopedModel):
    """A person who works at the factory (spec section 3.2).

    Not a user: most employees never sign in. `external_no` is the number the
    attendance terminal knows them by (`employeeNoString`), which is how punches
    find their employee. People are never deleted, only marked inactive or left,
    because punches, shifts and payslips point at them.
    """

    external_no = models.CharField(
        _("terminal number"),
        max_length=32,
        help_text=_("The employee number on the attendance terminal."),
    )
    first_name = models.CharField(_("first name"), max_length=100)
    last_name = models.CharField(_("last name"), max_length=100, blank=True)
    status = models.CharField(
        _("status"), max_length=16, choices=EmployeeStatus.choices, default=EmployeeStatus.ACTIVE
    )
    hire_date = models.DateField(_("hire date"), null=True, blank=True)
    leave_date = models.DateField(_("leave date"), null=True, blank=True)
    # A free list (production, day group, office, ...): the app suggests the ones in use.
    department = models.CharField(_("department"), max_length=64, blank=True)
    is_shift_worker = models.BooleanField(_("works shifts"), default=True)
    # Set when the record was created from the terminal (M2) and the office
    # has not completed it yet.
    needs_review = models.BooleanField(_("needs review"), default=False)

    class Meta:
        verbose_name = _("employee")
        verbose_name_plural = _("employees")
        ordering = ("last_name", "first_name", "external_no")
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=("company", "external_no"), name="people_employee_external_no_unique"
            ),
            models.CheckConstraint(
                condition=Q(leave_date__isnull=True)
                | Q(hire_date__isnull=True)
                | Q(leave_date__gte=F("hire_date")),
                name="people_employee_leave_after_hire",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.external_no})"

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part)

    def clean(self) -> None:
        super().clean()
        errors = check_status_dates(self.status, self.hire_date, self.leave_date)
        if errors:
            raise ValidationError(errors)
