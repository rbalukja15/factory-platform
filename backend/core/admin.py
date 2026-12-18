from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import Company, User


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "nipt", "timezone", "locale")
    search_fields = ("name", "nipt")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = (*(BaseUserAdmin.fieldsets or ()), (_("Company"), {"fields": ("company",)}))
    add_fieldsets = (*BaseUserAdmin.add_fieldsets, (_("Company"), {"fields": ("company",)}))
    list_display = ("username", "email", "first_name", "last_name", "company", "is_staff")
    list_filter = ("company", "is_staff", "is_superuser", "is_active")
