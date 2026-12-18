import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings as django_settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

DEFAULT_TIMEZONE = "Europe/Tirane"


def validate_timezone(value: str) -> None:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError(_("Unknown time zone: %(value)s"), params={"value": value}) from exc


class TimeStampedUUIDModel(models.Model):
    """UUID primary key and created/updated timestamps (spec section 3)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Company(TimeStampedUUIDModel):
    """The factory. Every business record belongs to one, so more can be added later."""

    name = models.CharField(_("name"), max_length=200)
    # Albanian tax id (NIPT), e.g. L12345678A. Optional until the office fills it in.
    nipt = models.CharField(_("NIPT"), max_length=20, blank=True)
    # Day boundaries (shifts, timesheets, pay periods) are computed in this zone.
    timezone = models.CharField(
        _("time zone"), max_length=64, default=DEFAULT_TIMEZONE, validators=[validate_timezone]
    )
    locale = models.CharField(
        _("language"), max_length=8, choices=django_settings.LANGUAGES, default="sq"
    )
    # Small per-company flags; anything with effective dates gets its own versioned model.
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = _("company")
        verbose_name_plural = _("companies")
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


class CompanyQuerySet(models.QuerySet):
    def for_company(self, company: Company) -> "CompanyQuerySet":
        return self.filter(company=company)

    def for_user(self, user) -> "CompanyQuerySet":
        """Only the records of the user's company; nothing for anonymous or unassigned users.

        Superusers get no exception: a user without a company sees no business data.
        """
        company_id = getattr(user, "company_id", None)
        if not getattr(user, "is_authenticated", False) or company_id is None:
            return self.none()
        return self.filter(company_id=company_id)


class CompanyScopedModel(TimeStampedUUIDModel):
    """Base for every business model: company FK, UUID pk and timestamps.

    Read through `Model.objects.for_user(request.user)` (or the API mixin in
    `core.scoping`), never through a bare `objects.all()` in a view.
    """

    company = models.ForeignKey(
        Company, on_delete=models.PROTECT, related_name="+", verbose_name=_("company")
    )

    objects = CompanyQuerySet.as_manager()

    class Meta:
        abstract = True


class User(AbstractUser):
    """Custom user from the first migration, so it can grow without swapping models.

    Email login and role arrive with M1-2 (spec section 3.1).
    """

    # Nullable so createsuperuser works before a company exists; a user without
    # a company sees no business data (CompanyQuerySet.for_user).
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
        verbose_name=_("company"),
    )
