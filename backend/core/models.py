import datetime
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings as django_settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

DEFAULT_TIMEZONE = "Europe/Tirane"
# The factory starts counting shifts and pay on this day; December 2026 is a dry run.
DEFAULT_COUNTING_STARTS_ON = datetime.date(2027, 1, 1)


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
    # Nothing before this local date becomes a shift, exception, timesheet day or pay
    # line. Punches before it are stored unchanged; only the dry-run report reads them.
    counting_starts_on = models.DateField(
        _("counting starts on"), default=DEFAULT_COUNTING_STARTS_ON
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


class Role(models.TextChoices):
    """What a user may do (spec section 9). One role per user."""

    OWNER = "owner", _("owner")
    OFFICE = "office", _("office")
    SHIFT_LEADER = "shift_leader", _("shift leader")
    ADMIN = "admin", _("admin")


class EmailUserManager(UserManager):
    """Users sign in with their email address; there is no username."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        # The whole address is lower-cased (Django only lower-cases the domain), so
        # "Ana@Fabrika.al" and "ana@fabrika.al" are one account.
        return (email or "").strip().lower()

    def get_by_natural_key(self, username):
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": username})

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Role.ADMIN)
        if extra_fields["is_staff"] is not True or extra_fields["is_superuser"] is not True:
            raise ValueError("A superuser needs is_staff=True and is_superuser=True")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """A person who signs in: email login, one company, one role (spec section 3.1).

    `role` decides what the user may do in the app (`core.permissions`).
    `is_staff`/`is_superuser` only open the Django admin, which is for whoever
    runs the server, not for the office.
    """

    username = None  # type: ignore[assignment]
    email = models.EmailField(_("email address"), unique=True)
    role = models.CharField(
        _("role"),
        max_length=20,
        choices=Role.choices,
        # The least access: a new user sees only what a shift leader sees until
        # an admin says otherwise.
        default=Role.SHIFT_LEADER,
    )
    language = models.CharField(
        _("language"), max_length=8, choices=django_settings.LANGUAGES, default="sq"
    )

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

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []  # noqa: RUF012 (declared as a ClassVar on AbstractBaseUser)

    objects = EmailUserManager()  # type: ignore[misc]

    class Meta(AbstractUser.Meta):
        constraints = [  # noqa: RUF012
            # unique=True alone is case-sensitive; logins match case-insensitively.
            models.UniqueConstraint(Lower("email"), name="core_user_email_ci_unique"),
        ]

    def __str__(self) -> str:
        return self.email

    def save(self, *args, **kwargs) -> None:
        # Also covers writes that skip full_clean() (shell, scripts, the API).
        self.email = EmailUserManager.normalize_email(self.email)
        super().save(*args, **kwargs)


class AuditAction(models.TextChoices):
    """What a write did. Add a value here when a new kind of write needs one."""

    CREATE = "create", _("create")
    UPDATE = "update", _("update")
    DELETE = "delete", _("delete")
    CORRECT = "correct", _("correct")
    RESOLVE = "resolve", _("resolve")
    APPROVE = "approve", _("approve")
    REJECT = "reject", _("reject")
    LOCK = "lock", _("lock")


class AuditLogImmutableError(Exception):
    """Audit entries are written once and never changed or deleted."""


class AuditLogQuerySet(CompanyQuerySet):
    def update(self, **kwargs):
        raise AuditLogImmutableError("Audit entries cannot be changed.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise AuditLogImmutableError("Audit entries cannot be changed.")

    def delete(self):
        raise AuditLogImmutableError("Audit entries cannot be deleted.")

    delete.queryset_only = True  # type: ignore[attr-defined]


class AuditLog(CompanyScopedModel):
    """Who changed which record, from what to what, and why (spec section 3.1).

    Written only through `core.audit.record()`, inside the same transaction as
    the write it describes. Never changed or deleted: the model, its queryset
    and a database trigger (migration 0004) all refuse.
    """

    # Null only for changes that belong to no company (a user who has none yet,
    # changed by an admin who has none either); those show in the Django admin only.
    company = models.ForeignKey(  # type: ignore[assignment]
        Company,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("company"),
    )
    updated_at = None  # type: ignore[assignment]  # entries never change

    # Null for a system job (terminal backfill, shift detection); actor_label names it.
    actor = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("actor"),
    )
    # The actor's email at the time, or the name of the system job.
    actor_label = models.CharField(_("actor"), max_length=254)
    action = models.CharField(_("action"), max_length=32)
    object_type = models.ForeignKey(
        "contenttypes.ContentType",
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("object type"),
    )
    object_id = models.CharField(_("object id"), max_length=64)
    object_repr = models.CharField(_("object"), max_length=200)
    before = models.JSONField(_("before"), null=True, blank=True)
    after = models.JSONField(_("after"), null=True, blank=True)
    reason = models.TextField(_("reason"))

    objects = AuditLogQuerySet.as_manager()  # type: ignore[misc]

    class Meta:
        verbose_name = _("audit entry")
        verbose_name_plural = _("audit log")
        ordering = ("-created_at",)
        indexes = [  # noqa: RUF012
            models.Index(
                fields=("object_type", "object_id", "-created_at"), name="core_audit_object_idx"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.object_repr} ({self.actor_label})"

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise AuditLogImmutableError("Audit entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditLogImmutableError("Audit entries cannot be deleted.")
