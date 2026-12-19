"""Session login, logout, me and password reset (M1-2)."""

import re
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from core.models import Role

pytestmark = pytest.mark.django_db

PASSWORD = "Sekret-i-gjate-42"


def csrf(client: APIClient) -> str:
    """What the app does first: fetch the CSRF cookie, then send it back as a header."""
    response = client.get(reverse("auth-csrf"))
    assert response.status_code == 204
    return client.cookies["csrftoken"].value


def login(client: APIClient, email: str, password: str = PASSWORD):
    token = csrf(client)
    return client.post(
        reverse("auth-login"),
        {"email": email, "password": password},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )


class TestLogin:
    def test_login_starts_a_session_and_returns_the_user(self, csrf_client, make_user, company_a):
        make_user(Role.OFFICE, email="zyra@example.com")
        response = login(csrf_client, "Zyra@Example.com")
        assert response.status_code == 200
        body = response.json()
        assert body["email"] == "zyra@example.com"
        assert body["role"] == "office"
        assert body["company"]["name"] == company_a.name
        assert "edit_employees" in body["capabilities"]
        assert "sessionid" in csrf_client.cookies
        assert csrf_client.get(reverse("auth-me")).status_code == 200

    def test_wrong_password_and_unknown_email_look_the_same(self, csrf_client, make_user):
        make_user(email="ana@example.com")
        wrong = login(csrf_client, "ana@example.com", "nope")
        unknown = login(csrf_client, "nobody@example.com", "nope")
        assert wrong.status_code == unknown.status_code == 400
        assert wrong.json() == unknown.json()
        assert "sessionid" not in csrf_client.cookies

    def test_inactive_user_cannot_log_in(self, csrf_client, make_user):
        make_user(email="ana@example.com", is_active=False)
        assert login(csrf_client, "ana@example.com").status_code == 400

    def test_login_needs_the_csrf_token(self, csrf_client, make_user):
        make_user(email="ana@example.com")
        csrf(csrf_client)
        response = csrf_client.post(
            reverse("auth-login"), {"email": "ana@example.com", "password": PASSWORD}, format="json"
        )
        assert response.status_code == 403
        assert "sessionid" not in csrf_client.cookies

    def test_repeated_failures_are_throttled(self, csrf_client, make_user):
        make_user(email="ana@example.com")
        statuses = [login(csrf_client, "ana@example.com", "nope").status_code for _ in range(6)]
        assert statuses[:5] == [400] * 5
        assert statuses[5] == 429
        # From this address, even the right password waits until the window passes.
        assert login(csrf_client, "ana@example.com").status_code == 429

    def test_failures_from_one_address_do_not_lock_the_user_out_elsewhere(self, make_user):
        make_user(email="ana@example.com")
        attacker = APIClient(enforce_csrf_checks=True, REMOTE_ADDR="203.0.113.9")
        for _ in range(6):
            login(attacker, "ana@example.com", "nope")
        assert login(attacker, "ana@example.com").status_code == 429
        ana = APIClient(enforce_csrf_checks=True, REMOTE_ADDR="198.51.100.7")
        assert login(ana, "ana@example.com").status_code == 200

    def test_successful_logins_do_not_count(self, make_user):
        make_user(email="ana@example.com")
        for _ in range(7):
            client = APIClient(enforce_csrf_checks=True)
            assert login(client, "ana@example.com").status_code == 200

    def test_one_ipv6_network_counts_as_one_client(self, make_user):
        # An IPv6 customer owns a whole /64 and could start fresh from each address.
        make_user(email="ana@example.com")
        for n in range(5):
            client = APIClient(enforce_csrf_checks=True, REMOTE_ADDR=f"2001:db8:1:2::{n + 1:x}")
            assert login(client, "ana@example.com", "nope").status_code == 400
        same_net = APIClient(enforce_csrf_checks=True, REMOTE_ADDR="2001:db8:1:2:ffff::9")
        assert login(same_net, "ana@example.com").status_code == 429
        other_net = APIClient(enforce_csrf_checks=True, REMOTE_ADDR="2001:db8:1:3::1")
        assert login(other_net, "ana@example.com").status_code == 200

    def test_per_address_limit_reads_the_address_caddy_adds(self):
        # Caddy appends the client's address to X-Forwarded-For (NUM_PROXIES=1).
        client = APIClient()

        def attempt(n: int, forwarded_for: str) -> int:
            return client.post(
                reverse("auth-login"),
                {"email": f"guess-{n}@example.com", "password": "nope"},
                format="json",
                HTTP_X_FORWARDED_FOR=forwarded_for,
            ).status_code

        assert [attempt(n, "192.0.2.1") for n in range(60)] == [400] * 60
        assert attempt(60, "192.0.2.1") == 429
        # A made-up entry in front, sent by the client itself, changes nothing.
        assert attempt(61, "10.9.9.9, 192.0.2.1") == 429
        # Another client is not held back.
        assert attempt(62, "192.0.2.2") == 400


class TestAdminLogin:
    """The Django admin's login is a second door to the same accounts."""

    def _post(self, client, password):
        return client.post(
            "/admin/login/?next=/admin/",
            {"username": "mario@example.com", "password": password},
        )

    def test_admin_login_still_works(self, client, django_user_model):
        django_user_model.objects.create_superuser("mario@example.com", password=PASSWORD)
        assert self._post(client, PASSWORD).status_code == 302

    def test_admin_login_is_throttled(self, client, django_user_model):
        django_user_model.objects.create_superuser("mario@example.com", password=PASSWORD)
        statuses = [self._post(client, "nope").status_code for _ in range(6)]
        assert statuses[:5] == [200] * 5  # the form again, with its error
        assert statuses[5] == 429
        assert self._post(client, PASSWORD).status_code == 429

    def test_a_signed_in_user_cannot_skip_the_admin_lock(
        self, client, django_user_model, make_user
    ):
        django_user_model.objects.create_superuser("mario@example.com", password=PASSWORD)
        client.force_login(make_user(Role.SHIFT_LEADER))
        statuses = [self._post(client, "nope").status_code for _ in range(6)]
        assert statuses[5] == 429


class TestLogoutAndMe:
    def test_logout_ends_the_session(self, csrf_client, make_user):
        make_user(email="ana@example.com")
        login(csrf_client, "ana@example.com")
        token = csrf_client.cookies["csrftoken"].value
        assert csrf_client.post(reverse("auth-logout"), HTTP_X_CSRFTOKEN=token).status_code == 204
        assert csrf_client.get(reverse("auth-me")).status_code == 403

    def test_logout_needs_the_csrf_token(self, csrf_client, make_user):
        make_user(email="ana@example.com")
        login(csrf_client, "ana@example.com")
        assert csrf_client.post(reverse("auth-logout")).status_code == 403
        assert csrf_client.get(reverse("auth-me")).status_code == 200

    def test_me_needs_login(self, csrf_client):
        assert csrf_client.get(reverse("auth-me")).status_code == 403

    def test_user_can_change_only_their_language(self, csrf_client, make_user):
        make_user(Role.SHIFT_LEADER, email="ana@example.com")
        login(csrf_client, "ana@example.com")
        token = csrf_client.cookies["csrftoken"].value
        response = csrf_client.patch(
            reverse("auth-me"),
            {"language": "en", "role": "admin", "email": "x@example.com"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert response.status_code == 200
        user = get_user_model().objects.get()
        assert (user.language, user.role, user.email) == ("en", "shift_leader", "ana@example.com")


def _reset_link(message) -> tuple[str, str]:
    match = re.search(r"/reset-password\?uid=([\w-]+)&token=([\w-]+)", message.body)
    assert match, message.body
    return match.group(1), match.group(2)


class TestPasswordReset:
    def test_reset_email_sends_a_working_link(self, csrf_client, make_user):
        user = make_user(email="ana@example.com", language="sq")
        token = csrf(csrf_client)
        response = csrf_client.post(
            reverse("auth-password-reset"),
            {"email": "ANA@example.com"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert response.status_code == 204
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["ana@example.com"]
        assert "fjalëkalim" in mail.outbox[0].subject.lower()
        assert "http://testserver/reset-password?" in mail.outbox[0].body
        uid, reset_token = _reset_link(mail.outbox[0])

        response = csrf_client.post(
            reverse("auth-password-reset-confirm"),
            {"uid": uid, "token": reset_token, "new_password": "Nje-tjeter-shume-e-gjate"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert response.status_code == 204
        user.refresh_from_db()
        assert user.check_password("Nje-tjeter-shume-e-gjate")
        # The link works once.
        again = csrf_client.post(
            reverse("auth-password-reset-confirm"),
            {"uid": uid, "token": reset_token, "new_password": "Edhe-nje-tjeter-99"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert again.status_code == 400

    def test_unknown_or_inactive_email_answers_the_same_and_sends_nothing(
        self, csrf_client, make_user
    ):
        make_user(email="gone@example.com", is_active=False)
        token = csrf(csrf_client)
        for email in ("nobody@example.com", "gone@example.com"):
            response = csrf_client.post(
                reverse("auth-password-reset"),
                {"email": email},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
            assert response.status_code == 204
        assert mail.outbox == []

    def test_english_user_gets_an_english_email(self, csrf_client, make_user):
        make_user(email="ana@example.com", language="en")
        token = csrf(csrf_client)
        csrf_client.post(
            reverse("auth-password-reset"),
            {"email": "ana@example.com"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert "password" in mail.outbox[0].subject.lower()

    def test_reset_requests_are_capped_per_sender_not_for_everyone(self, make_user):
        make_user(email="ana@example.com")

        def ask(address: str) -> int:
            return (
                APIClient(REMOTE_ADDR=address)
                .post(reverse("auth-password-reset"), {"email": "ana@example.com"}, format="json")
                .status_code
            )

        assert [ask("203.0.113.9") for _ in range(6)] == [204] * 5 + [429]
        # Ana asking from her own phone is not held back by someone else's requests.
        assert ask("198.51.100.7") == 204

    def test_reset_answers_the_same_when_the_queue_is_down(
        self, csrf_client, make_user, monkeypatch
    ):
        from core import auth

        def broker_down(*args, **kwargs):
            raise ConnectionError("redis down")

        monkeypatch.setattr(auth.send_password_reset_email, "delay", broker_down)
        make_user(email="ana@example.com")
        token = csrf(csrf_client)
        for email in ("ana@example.com", "nobody@example.com"):
            response = csrf_client.post(
                reverse("auth-password-reset"),
                {"email": email},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
            assert response.status_code == 204, email

    def test_bad_token_and_weak_password_are_rejected(self, csrf_client, make_user):
        user = make_user(email="ana@example.com")
        token = csrf(csrf_client)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        url = reverse("auth-password-reset-confirm")
        bad = csrf_client.post(
            url,
            {"uid": uid, "token": "nope", "new_password": "Nje-tjeter-shume-e-gjate"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert bad.status_code == 400
        weak = csrf_client.post(
            url,
            {"uid": uid, "token": default_token_generator.make_token(user), "new_password": "123"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        assert weak.status_code == 400
        assert "new_password" in weak.json()
        user.refresh_from_db()
        assert user.check_password(PASSWORD)


# Every endpoint in the app so far, and which roles get through. Grows with each app.
ENDPOINTS = [
    # (url name, method, allowed roles; None = anyone, even signed out, query string)
    ("auth-csrf", "get", None, ""),
    ("auth-me", "get", set(Role), ""),
    ("current-company", "get", set(Role), ""),
    # History of users and companies: settings, so admins only. Other kinds of
    # record get their reader in core.audit.READ_CAPABILITY.
    ("audit-log", "get", {Role.ADMIN}, f"?object_type=core.company&object_id={uuid.uuid4()}"),
    ("audit-log", "get", {Role.ADMIN}, "?object_type=core.user&object_id=1"),
    # Everyone who signs in sees employees; writes are tested in people/tests.
    ("employee-list", "get", set(Role), ""),
    ("employee-departments", "get", set(Role), ""),
    (
        "audit-log",
        "get",
        {Role.OFFICE, Role.ADMIN},
        f"?object_type=people.employee&object_id={uuid.uuid4()}",
    ),
    # Devices are system settings: admin only.
    ("device-list", "get", {Role.ADMIN}, ""),
    # Settings are the admin's; everyone who sees timesheets reads the holidays.
    ("shift-template-list", "get", {Role.ADMIN}, ""),
    ("detection-settings-list", "get", {Role.ADMIN}, ""),
    ("holiday-list", "get", set(Role), ""),
    (
        "audit-log",
        "get",
        {Role.ADMIN},
        f"?object_type=shifts.shifttemplate&object_id={uuid.uuid4()}",
    ),
    (
        "audit-log",
        "get",
        {Role.ADMIN},
        f"?object_type=shifts.detectionsettings&object_id={uuid.uuid4()}",
    ),
    ("audit-log", "get", {Role.ADMIN}, f"?object_type=timesheets.holiday&object_id={uuid.uuid4()}"),
]


@pytest.mark.parametrize(("name", "method", "allowed", "query"), ENDPOINTS)
@pytest.mark.parametrize("role", [None, *Role])
def test_each_role_reaches_only_what_it_may(make_user, name, method, allowed, query, role) -> None:
    client = APIClient()
    if role is not None:
        client.force_authenticate(make_user(role))
    response = getattr(client, method)(reverse(name) + query)
    may = allowed is None or (role is not None and role in allowed)
    assert (response.status_code < 400) == may, (name, role, response.status_code)
