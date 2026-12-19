from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from core.admin import AuditedAdminMixin, AuditReasonForm

from .models import Device


class DeviceForm(AuditReasonForm):
    rotate_token = forms.BooleanField(
        label=_("Make a new ingest URL"),
        required=False,
        help_text=_("The old URL stops working at once. The new one is shown once."),
    )

    class Meta:
        model = Device
        fields = ("company", "name", "model", "serial", "lan_address", "is_active")


@admin.register(Device)
class DeviceAdmin(AuditedAdminMixin, admin.ModelAdmin):
    """Make a terminal and see its ingest URL, once. Switch it off instead of deleting."""

    form = DeviceForm
    fieldsets = ((None, {"fields": (*DeviceForm.Meta.fields, "rotate_token")}),)
    list_display = ("name", "model", "company", "is_active", "last_event_at")
    list_filter = ("company", "is_active")
    readonly_fields = ("last_event_at", "last_backfill_at")

    def get_readonly_fields(self, request, obj=None):
        # A device's events belong to its company; moving it would strand them.
        return (*super().get_readonly_fields(request, obj), *(("company",) if obj else ()))

    def save_model(self, request, obj, form, change) -> None:
        token = None
        if not change or form.cleaned_data.get("rotate_token"):
            token = obj.rotate_token()
        super().save_model(request, obj, form, change)
        if token:
            path = reverse("ingest-hikvision", args=[token])
            self.message_user(
                request,
                _("Ingest URL (shown once, copy it now): %(url)s")
                % {"url": request.build_absolute_uri(path)},
                level=messages.WARNING,
            )
