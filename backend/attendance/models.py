import hashlib
import secrets

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import CompanyQuerySet, CompanyScopedModel


def hash_token(token: str) -> str:
    # The token is 32 random bytes, so a fast hash is enough: there is nothing to guess.
    return hashlib.sha256(token.encode()).hexdigest()


class Device(CompanyScopedModel):
    """An attendance terminal that pushes its events to us (spec section 3.3)."""

    name = models.CharField(_("name"), max_length=100)
    model = models.CharField(_("model"), max_length=100, blank=True)
    serial = models.CharField(_("serial number"), max_length=100, blank=True)
    lan_address = models.CharField(_("address on the factory network"), max_length=100, blank=True)
    # Only the hash is stored. The token itself is shown once, when it is made.
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    # Not secret, and changes on every rotation, so a rotation always shows in the audit log.
    token_rotated_at = models.DateTimeField(null=True, blank=True, editable=False)
    last_event_at = models.DateTimeField(_("last event"), null=True, blank=True, editable=False)
    last_backfill_at = models.DateTimeField(
        _("last backfill"), null=True, blank=True, editable=False
    )
    is_active = models.BooleanField(_("active"), default=True)

    # Left out of audit entries: a hash of a credential has no business in a log.
    audit_exclude = ("token_hash",)

    class Meta:
        verbose_name = _("device")
        verbose_name_plural = _("devices")
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name

    def rotate_token(self) -> str:
        """Make a new token, keep its hash, and return it. Not saved; the caller saves."""
        token = secrets.token_urlsafe(32)
        self.token_hash = hash_token(token)
        self.token_rotated_at = timezone.now()
        return token

    @classmethod
    def find_by_token(cls, token: str) -> "Device | None":
        if not token:
            return None
        return cls.objects.filter(token_hash=hash_token(token)).first()


class RawEventQuerySet(CompanyQuerySet):
    """Raw events are never edited or deleted, by any path (the save() guard is one of them)."""

    def update(self, **kwargs):
        raise ValueError("A raw event is never edited.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("A raw event is never edited.")

    def delete(self):
        raise ValueError("A raw event is never deleted.")


class RawEvent(CompanyScopedModel):
    """A body exactly as the terminal (or an import) sent it. Never edited (spec section 3.3)."""

    class Via(models.TextChoices):
        PUSH = "push", _("push")
        BACKFILL = "backfill", _("backfill")
        MANUAL_IMPORT = "manual_import", _("manual import")

    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="raw_events")
    received_via = models.CharField(max_length=20, choices=Via.choices, default=Via.PUSH)
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    content_type = models.CharField(max_length=255, blank=True)
    # Bytes, not JSON: a malformed or multipart body is kept as it arrived.
    body = models.BinaryField()

    objects = RawEventQuerySet.as_manager()  # type: ignore[misc]

    class Meta:
        verbose_name = _("raw event")
        verbose_name_plural = _("raw events")
        ordering = ("received_at", "id")
        indexes = (models.Index(fields=["device", "received_at"]),)

    def delete(self, *args, **kwargs):
        raise ValueError("A raw event is never deleted.")

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise ValueError("A raw event is never edited.")
        super().save(*args, **kwargs)
