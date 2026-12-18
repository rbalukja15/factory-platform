"""Session login for the same-origin PWA (spec section 10: auth/login, logout, me).

The browser keeps Django's session cookie; there are no tokens in JavaScript.
The app first calls `auth/csrf` for the `csrftoken` cookie and sends it back as
the `X-CSRFToken` header on every POST, PATCH and DELETE, login included.
"""

import hashlib
import ipaddress
import logging

from django.contrib import admin
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import get_token
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import Throttled
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView

from . import audit
from .models import AuditAction
from .serializers import (
    LoginSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
)
from .tasks import send_password_reset_email

logger = logging.getLogger(__name__)


class SignedOutView(APIView):
    """A view anyone may call, that still checks CSRF.

    DRF checks CSRF only for signed-in session users; login and password reset
    come from signed-out browsers, so they check it here (no login CSRF).
    """

    authentication_classes = (SessionAuthentication,)
    permission_classes = (AllowAny,)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            SessionAuthentication().enforce_csrf(request)


class ClientNetworkMixin:
    """The client for throttling: its address, or its /64 for IPv6.

    One IPv6 customer owns a whole /64 and could start a fresh count from each
    address in it.
    """

    def get_ident(self, request):
        ident = super().get_ident(request)
        try:
            address = ipaddress.ip_address(ident)
        except ValueError:
            return ident
        if address.version == 6:
            return str(ipaddress.ip_network(f"{address}/64", strict=False))
        return ident


class AuthIPThrottle(ClientNetworkMixin, AnonRateThrottle):
    """Per client address, for everyone (AnonRateThrottle skips signed-in users)."""

    scope = "auth_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class AuthEmailThrottle(ClientNetworkMixin, SimpleRateThrottle):
    """Reset requests per email and client address: caps the mail one sender can
    send to an inbox, without letting anyone block a colleague's own reset."""

    scope = "auth_email"

    def get_cache_key(self, request, view):
        email = request.data.get("email") if hasattr(request.data, "get") else None
        if not isinstance(email, str) or not email.strip():
            return None
        ident = f"{email.strip().lower()}|{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class LoginFailures:
    """Failed sign-ins for one email from one client address.

    Only failures count, and per address, so nobody can lock a named person out
    by sending wrong passwords for their email: the lock holds only where the
    failures came from. Guessing across many emails is held back by
    AuthIPThrottle instead.

    shortcut: the factory shares one address, so someone on its network can
    still lock a coworker out for WINDOW by failing for their email. Accepted
    for now (minutes, no data); a per-email ceiling would close it.
    Needs Redis (CACHES): with Redis down, login answers 500.
    """

    LIMIT = 5
    WINDOW = 5 * 60  # seconds

    def __init__(self, request: HttpRequest, email: str) -> None:
        # get_ident reads only request.META, which a plain Django request has too.
        ident = AuthIPThrottle().get_ident(request)
        digest = hashlib.sha256(f"{email.strip().lower()}|{ident}".encode()).hexdigest()
        self.key = f"auth:login-failures:{digest}"

    def blocked(self) -> bool:
        return cache.get(self.key, 0) >= self.LIMIT

    def record(self) -> None:
        cache.add(self.key, 0, self.WINDOW)
        try:
            cache.incr(self.key)
        except ValueError:  # expired between add and incr
            cache.set(self.key, 1, self.WINDOW)

    def clear(self) -> None:
        cache.delete(self.key)


TOO_MANY_ATTEMPTS = _("Too many attempts. Try again in a few minutes.")


def admin_login(request: HttpRequest, extra_context=None) -> HttpResponse:
    """The Django admin's login, with the same limits as the app's login.

    It accepts the same accounts, the most powerful ones included, so it must
    not be an unthrottled second door.
    """
    if request.method != "POST":
        return admin.site.login(request, extra_context)
    failures = LoginFailures(request, request.POST.get("username", ""))
    if failures.blocked() or not AuthIPThrottle().allow_request(request, None):  # type: ignore[arg-type]
        return HttpResponse(TOO_MANY_ATTEMPTS, status=429, content_type="text/plain; charset=utf-8")
    response = admin.site.login(request, extra_context)
    # Judged by the answer, not request.user: a signed-in app user posting wrong
    # admin passwords stays authenticated. Success is the redirect to `next`.
    if response.status_code == 302:
        failures.clear()
    else:
        failures.record()
    return response


@extend_schema(request=None, responses={204: None})
class CsrfView(APIView):
    """Sets the `csrftoken` cookie. Call it once before the first POST."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request: Request) -> Response:
        get_token(request)  # makes CsrfViewMiddleware set the cookie on this response
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(request=LoginSerializer, responses={200: MeSerializer})
class LoginView(SignedOutView):
    throttle_classes = (AuthIPThrottle,)

    def post(self, request: Request) -> Response:
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        failures = LoginFailures(request, data.validated_data["email"])
        if failures.blocked():
            raise Throttled(detail=str(TOO_MANY_ATTEMPTS))
        user = authenticate(
            request,
            username=data.validated_data["email"],
            password=data.validated_data["password"],
        )
        if user is None:
            failures.record()
            # Same answer for an unknown email, a wrong password and an inactive user.
            raise serializers.ValidationError(
                {"detail": _("Email or password is wrong.")}, code="invalid_credentials"
            )
        failures.clear()
        login(request, user)
        return Response(MeSerializer(user).data)


@extend_schema(request=None, responses={204: None})
class LogoutView(SignedOutView):
    """Ends the session. Signed-out callers get 204 too: the outcome is the same."""

    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """The signed-in user. PATCH changes their own language and nothing else."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses={200: MeSerializer})
    def get(self, request: Request) -> Response:
        return Response(MeSerializer(request.user).data)

    @extend_schema(request=MeSerializer, responses={200: MeSerializer})
    def patch(self, request: Request) -> Response:
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


@extend_schema(request=PasswordResetSerializer, responses={204: None})
class PasswordResetView(SignedOutView):
    """Emails a reset link if an active account has this address.

    Always 204, and the email goes out from the worker, so the answer is the
    same whether the address has an account; the timing differs only by one
    queue write.
    """

    throttle_classes = (AuthIPThrottle, AuthEmailThrottle)

    def post(self, request: Request) -> Response:
        data = PasswordResetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = (
            get_user_model()
            .objects.filter(email__iexact=data.validated_data["email"], is_active=True)
            .first()
        )
        if user is not None and user.has_usable_password():
            try:
                send_password_reset_email.delay(user.pk, request.build_absolute_uri("/"))
            except Exception:
                # Still 204: an error only for real accounts would tell which exist.
                logger.exception("password reset: could not queue the email")
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(request=PasswordResetConfirmSerializer, responses={204: None})
class PasswordResetConfirmView(SignedOutView):
    """Sets a new password from the emailed link. The link stops working once used."""

    throttle_classes = (AuthIPThrottle,)

    def post(self, request: Request) -> Response:
        data = PasswordResetConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = self._user_for(data.validated_data["uid"])
        if user is None or not default_token_generator.check_token(
            user, data.validated_data["token"]
        ):
            raise serializers.ValidationError(
                {"detail": _("This link is invalid or has expired.")}, code="invalid_link"
            )
        password = data.validated_data["new_password"]
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
        # Changing the password also signs the user out of every other session.
        with transaction.atomic():
            user.set_password(password)
            user.save(update_fields=["password"])
            # Passwords never enter a snapshot: the entry keeps who and when.
            audit.record(user, AuditAction.UPDATE, user, reason="Password reset by email link")
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _user_for(uid: str):
        try:
            pk = force_str(urlsafe_base64_decode(uid))
            return get_user_model().objects.get(pk=pk, is_active=True)
        except (ValueError, TypeError, OverflowError, get_user_model().DoesNotExist):
            return None
