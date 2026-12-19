from django.contrib import admin

from core.admin import AuditedAdminMixin, AuditReasonForm

from .models import Holiday


class HolidayForm(AuditReasonForm):
    class Meta:
        model = Holiday
        fields = ("company", "date", "name", "is_paid")


@admin.register(Holiday)
class HolidayAdmin(AuditedAdminMixin, admin.ModelAdmin):
    form = HolidayForm
    fieldsets = ((None, {"fields": HolidayForm.Meta.fields}),)
    list_display = ("date", "name", "is_paid", "company")
    list_filter = ("company", "is_paid")
