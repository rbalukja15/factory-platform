from django.contrib import admin

from core.admin import AuditedAdminMixin, AuditReasonForm

from .models import DetectionSettings, ShiftTemplate


class ShiftTemplateForm(AuditReasonForm):
    class Meta:
        model = ShiftTemplate
        fields = (
            "company",
            "code",
            "name_sq",
            "name_en",
            "start_time",
            "end_time",
            "paid_minutes",
            "is_active",
            "effective_from",
        )


@admin.register(ShiftTemplate)
class ShiftTemplateAdmin(AuditedAdminMixin, admin.ModelAdmin):
    """For whoever runs the server; the admin uses Settings in the app."""

    form = ShiftTemplateForm
    fieldsets = ((None, {"fields": ShiftTemplateForm.Meta.fields}),)
    list_display = ("code", "effective_from", "start_time", "end_time", "company")
    list_filter = ("company", "code")


class DetectionSettingsForm(AuditReasonForm):
    class Meta:
        model = DetectionSettings
        fields = (
            "company",
            "effective_from",
            "dedupe_window_minutes",
            "start_tolerance_before_minutes",
            "start_tolerance_after_minutes",
            "end_tolerance_before_minutes",
            "end_tolerance_after_minutes",
            "min_shift_minutes",
            "max_shift_minutes",
            "allow_doubles",
            "use_104_as_fallback",
        )


@admin.register(DetectionSettings)
class DetectionSettingsAdmin(AuditedAdminMixin, admin.ModelAdmin):
    form = DetectionSettingsForm
    fieldsets = ((None, {"fields": DetectionSettingsForm.Meta.fields}),)
    list_display = ("effective_from", "company")
    list_filter = ("company",)
