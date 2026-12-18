from django.contrib import admin

from core.admin import AuditedAdminMixin, AuditReasonForm

from .models import Employee


class EmployeeForm(AuditReasonForm):
    class Meta:
        model = Employee
        fields = (
            "company",
            "external_no",
            "first_name",
            "last_name",
            "status",
            "hire_date",
            "leave_date",
            "department",
            "is_shift_worker",
            "needs_review",
        )


@admin.register(Employee)
class EmployeeAdmin(AuditedAdminMixin, admin.ModelAdmin):
    """For whoever runs the server; the office uses the app. Never deleted, only marked left."""

    form = EmployeeForm
    fieldsets = ((None, {"fields": EmployeeForm.Meta.fields}),)
    list_display = ("external_no", "first_name", "last_name", "department", "status", "company")
    list_filter = ("company", "status", "department", "is_shift_worker", "needs_review")
    search_fields = ("external_no", "first_name", "last_name")
