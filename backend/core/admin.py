from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.utils.translation import gettext_lazy as _

from . import audit
from .models import AuditLog, Company, User


class AuditReasonForm(forms.ModelForm):
    """Adds the reason every audited change needs (core.audit)."""

    audit_reason = forms.CharField(
        label=_("Reason for this change"),
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text=_("Kept in the audit log with the change."),
    )


class AuditedAdminMixin(admin.ModelAdmin):
    """Admin changes write an audit entry with the reason typed in the form.

    Records are deactivated, not deleted, so delete is switched off: an audit
    entry would have no reason, and PROTECT links would refuse it anyway.
    """

    def get_fieldsets(self, request, obj=None):
        return (*super().get_fieldsets(request, obj), (_("Audit"), {"fields": ("audit_reason",)}))

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def save_model(self, request, obj, form, change) -> None:
        # Read before the save; many-to-many fields are saved later, in save_related.
        form.audit_before = audit.snapshot(type(obj).objects.get(pk=obj.pk)) if change else None
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change) -> None:
        super().save_related(request, form, formsets, change)
        obj, before = form.instance, form.audit_before
        after = audit.snapshot(obj)
        if before == after:
            self.message_user(request, _("Nothing changed, so no audit entry was written."))
            return
        audit.record(
            request.user,
            audit.AuditAction.UPDATE if change else audit.AuditAction.CREATE,
            obj,
            before,
            after,
            reason=form.cleaned_data["audit_reason"],
        )


class CompanyForm(AuditReasonForm):
    class Meta:
        model = Company
        fields = ("name", "nipt", "timezone", "locale", "counting_starts_on", "settings")


@admin.register(Company)
class CompanyAdmin(AuditedAdminMixin, admin.ModelAdmin):
    form = CompanyForm
    fieldsets = ((None, {"fields": CompanyForm.Meta.fields}),)
    list_display = ("name", "nipt", "timezone", "locale")
    search_fields = ("name", "nipt")


class UserCreationForm(AdminUserCreationForm, AuditReasonForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User
        fields = ("email",)


class UserChangeFormEmail(UserChangeForm, AuditReasonForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"  # noqa: DJ007 (as Django's UserChangeForm; the fieldsets pick)


@admin.register(User)
class UserAdmin(AuditedAdminMixin, BaseUserAdmin):
    """Users sign in by email. An admin resets a forgotten password from the
    "Reset password" link on the change page (or `manage.py changepassword`).
    Users who leave are deactivated (untick "active"), never deleted."""

    form = UserChangeFormEmail
    add_form = UserCreationForm
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Personal info"), {"fields": ("first_name", "last_name", "language")}),
        (_("Access"), {"fields": ("company", "role", "is_active")}),
        (
            _("Django admin"),
            {
                "classes": ("collapse",),
                "fields": ("is_staff", "is_superuser", "groups", "user_permissions"),
            },
        ),
        (_("Important dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "company", "role", "usable_password", "password1", "password2"),
            },
        ),
    )
    list_display = ("email", "first_name", "last_name", "company", "role", "is_active")
    list_filter = ("company", "role", "is_active", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read only: entries are written by core.audit.record() and never change."""

    list_display = ("created_at", "action", "object_type", "object_repr", "actor_label", "reason")
    list_filter = ("action", "object_type", "company")
    search_fields = ("object_id", "object_repr", "actor_label", "reason")
    date_hierarchy = "created_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
