from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from attendance.views import ingest_hikvision
from core.auth import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetView,
    admin_login,
)
from core.views import AuditLogView, current_company, health

urlpatterns = [
    # Before admin.site.urls, so it replaces the admin's own login view.
    path("admin/login/", admin_login, name="admin-login"),
    path("admin/", admin.site.urls),
    path("api/health", health, name="health"),
    # The terminal's push: no session, the token in the URL is the credential.
    path("api/ingest/hikvision/<str:token>/", ingest_hikvision, name="ingest-hikvision"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    # Versioned endpoints go under api/v1/ as the apps arrive (spec section 10).
    path("api/v1/company/", current_company, name="current-company"),
    path("api/v1/audit/", AuditLogView.as_view(), name="audit-log"),
    path("api/v1/", include("people.urls")),
    path("api/v1/", include("attendance.urls")),
    path("api/v1/", include("shifts.urls")),
    path("api/v1/", include("timesheets.urls")),
    path("api/v1/auth/csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("api/v1/auth/login/", LoginView.as_view(), name="auth-login"),
    path("api/v1/auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("api/v1/auth/me/", MeView.as_view(), name="auth-me"),
    path("api/v1/auth/password-reset/", PasswordResetView.as_view(), name="auth-password-reset"),
    path(
        "api/v1/auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
]
