"""Audit log: one entry per business write, with who, what, before/after and why (M1-3)."""

import datetime
import uuid
from decimal import Decimal

import pytest
from django.contrib.contenttypes.models import ContentType
from django.db import DatabaseError, connection, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core import audit
from core.models import AuditLog, Role
from core.tests.scoping_app.models import Widget

pytestmark = pytest.mark.django_db


def audit_url(obj) -> str:
    return f"{reverse('audit-log')}?object_type={obj._meta.label_lower}&object_id={obj.pk}"


class TestRecord:
    def test_records_who_what_before_after_and_why(self, make_user, company_a):
        office = make_user(Role.OFFICE)
        widget = Widget.objects.create(company=company_a, name="old")
        before = audit.snapshot(widget)
        widget.name = "new"
        widget.save()

        entry = audit.record(
            office, "update", widget, before, audit.snapshot(widget), reason="Typo in the name"
        )

        entry.refresh_from_db()
        assert entry.company == company_a
        assert entry.actor == office
        assert entry.actor_label == office.email
        assert entry.action == "update"
        assert entry.object_type == ContentType.objects.get_for_model(Widget)
        assert entry.object_id == str(widget.pk)
        assert entry.object_repr == str(widget)
        # An update keeps only what changed, so the history reads as a diff.
        assert entry.before == {"name": "old"}
        assert entry.after == {"name": "new"}
        assert entry.reason == "Typo in the name"

    def test_create_and_delete_keep_the_whole_record(self, make_user, company_a):
        widget = Widget.objects.create(company=company_a, name="w")
        created = audit.record(
            make_user(), "create", widget, after=audit.snapshot(widget), reason="r"
        )
        assert created.before is None
        assert created.after["name"] == "w"
        assert created.after["company"] == str(company_a.pk)

    def test_a_reason_is_required(self, make_user, company_a):
        widget, user = Widget.objects.create(company=company_a, name="w"), make_user()
        for reason in ("", "   "):
            with pytest.raises(ValueError, match="reason"):
                audit.record(user, "update", widget, reason=reason)
        assert AuditLog.objects.count() == 0

    def test_unknown_action_is_refused(self, make_user, company_a):
        widget = Widget.objects.create(company=company_a, name="w")
        with pytest.raises(ValueError, match="action"):
            audit.record(make_user(), "frobnicate", widget, reason="r")

    def test_system_actor(self, company_a):
        widget = Widget.objects.create(company=company_a, name="w")
        nightly = audit.record("terminal backfill", "create", widget, reason="Nightly backfill")
        anonymous = audit.record(None, "create", widget, reason="Seed")
        assert (nightly.actor, nightly.actor_label) == (None, "terminal backfill")
        assert (anonymous.actor, anonymous.actor_label) == (None, "system")

    def test_a_long_job_name_is_cut_not_refused(self, company_a):
        widget = Widget.objects.create(company=company_a, name="w")
        entry = audit.record("j" * 300, "create", widget, reason="r")
        entry.refresh_from_db()
        assert entry.actor_label == "j" * 254

    def test_signed_out_user_is_not_an_actor(self, company_a):
        from django.contrib.auth.models import AnonymousUser

        widget = Widget.objects.create(company=company_a, name="w")
        with pytest.raises(ValueError, match="actor"):
            audit.record(AnonymousUser(), "update", widget, reason="r")

    def test_company_comes_from_the_record(
        self, make_user, company_a, company_b, django_user_model
    ):
        admin = make_user(Role.ADMIN)
        assert audit.record(admin, "update", company_b, reason="r").company == company_b
        other = django_user_model.objects.create_user("b@example.com", company=company_b)
        assert audit.record(admin, "update", other, reason="r").company == company_b
        # A user without a company falls back to the actor's.
        loose = django_user_model.objects.create_user("loose@example.com")
        assert audit.record(admin, "update", loose, reason="r").company == company_a

    def test_values_are_stored_as_json(self, make_user, company_a):
        when = datetime.datetime(2026, 12, 18, 6, 0, tzinfo=datetime.UTC)
        key = uuid.uuid4()
        entry = audit.record(
            make_user(),
            "correct",
            company_a,
            before={"at": when, "hours": Decimal("7.50"), "id": key},
            after={"at": when, "hours": Decimal("8.00"), "id": key},
            reason="r",
        )
        entry.refresh_from_db()
        assert entry.before == {"hours": "7.50"}
        assert entry.after == {"hours": "8.00"}

    def test_snapshot_leaves_out_the_password(self, make_user):
        snap = audit.snapshot(make_user())
        assert "password" not in snap
        assert snap["role"] == Role.SHIFT_LEADER
        assert "id" not in snap and "updated_at" not in snap


class TestImmutable:
    @pytest.fixture
    def entry(self, make_user, company_a):
        return audit.record(make_user(), "update", company_a, reason="r")

    def test_saving_an_entry_again_is_refused(self, entry):
        entry.reason = "changed"
        with pytest.raises(audit.AuditLogImmutableError):
            entry.save()

    def test_deleting_an_entry_is_refused(self, entry):
        with pytest.raises(audit.AuditLogImmutableError):
            entry.delete()
        with pytest.raises(audit.AuditLogImmutableError):
            AuditLog.objects.all().delete()
        with pytest.raises(audit.AuditLogImmutableError):
            AuditLog.objects.update(reason="changed")
        assert AuditLog.objects.get().reason == "r"

    def test_the_database_refuses_changes_too(self, entry):
        for sql in (
            "UPDATE core_auditlog SET reason = 'changed'",
            "DELETE FROM core_auditlog",
        ):
            with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cur:
                cur.execute(sql)
        assert AuditLog.objects.get().reason == "r"


class TestAdmin:
    @pytest.fixture
    def admin_client(self, client, django_user_model, company_a):
        superuser = django_user_model.objects.create_superuser(
            "root@example.com", password="x", company=company_a
        )
        client.force_login(superuser)
        return client

    def test_entries_are_read_only_in_the_admin(self, admin_client, make_user, company_a):
        entry = audit.record(make_user(), "update", company_a, reason="r")
        change_url = reverse("admin:core_auditlog_change", args=[entry.pk])
        assert admin_client.get(reverse("admin:core_auditlog_changelist")).status_code == 200
        assert admin_client.get(change_url).status_code == 200
        assert admin_client.post(change_url, {"reason": "changed"}).status_code == 403
        delete_url = reverse("admin:core_auditlog_delete", args=[entry.pk])
        assert admin_client.post(delete_url, {"post": "yes"}).status_code == 403
        assert admin_client.get(reverse("admin:core_auditlog_add")).status_code == 403
        assert AuditLog.objects.get().reason == "r"

    def test_editing_a_company_needs_a_reason_and_is_audited(self, admin_client, company_a):
        url = reverse("admin:core_company_change", args=[company_a.pk])
        form = {
            "name": "Fabrika e re",
            "nipt": "",
            "timezone": "Europe/Tirane",
            "locale": "sq",
            "counting_starts_on": "2027-01-01",
        }

        without = admin_client.post(url, {**form, "settings": "{}"})
        assert without.status_code == 200  # the form comes back with an error
        assert AuditLog.objects.count() == 0

        response = admin_client.post(url, {**form, "settings": "{}", "audit_reason": "New name"})
        assert response.status_code == 302
        entry = AuditLog.objects.get()
        assert (entry.action, entry.object_id, entry.reason) == (
            "update",
            str(company_a.pk),
            "New name",
        )
        assert entry.before == {"name": "Fabrika A"}
        assert entry.after == {"name": "Fabrika e re"}
        assert entry.actor_label == "root@example.com"

    def test_changing_the_counting_start_date_is_audited(self, admin_client, company_a):
        url = reverse("admin:core_company_change", args=[company_a.pk])
        form = {
            "name": "Fabrika A",
            "nipt": "",
            "timezone": "Europe/Tirane",
            "locale": "sq",
            "settings": "{}",
            "counting_starts_on": "2027-02-01",
            "audit_reason": "Counting starts a month later",
        }
        assert admin_client.post(url, form).status_code == 302
        entry = AuditLog.objects.get()
        assert entry.before == {"counting_starts_on": "2027-01-01"}
        assert entry.after == {"counting_starts_on": "2027-02-01"}
        assert entry.reason == "Counting starts a month later"

    def test_changing_a_users_role_is_audited(self, admin_client, make_user, company_a):
        ana = make_user(Role.SHIFT_LEADER, email="ana@example.com")
        url = reverse("admin:core_user_change", args=[ana.pk])
        page = admin_client.get(url)
        assert b'name="audit_reason"' in page.content
        response = admin_client.post(
            url,
            {
                "email": "ana@example.com",
                "first_name": "",
                "last_name": "",
                "language": "sq",
                "company": str(company_a.pk),
                "role": Role.OFFICE,
                "is_active": "on",
                "last_login_0": "",
                "last_login_1": "",
                "date_joined_0": "2026-12-18",
                "date_joined_1": "08:00:00",
                "audit_reason": "Moved to the office",
            },
        )
        assert response.status_code == 302, response.content
        entry = AuditLog.objects.get()
        assert entry.before["role"] == Role.SHIFT_LEADER
        assert entry.after["role"] == Role.OFFICE
        assert entry.reason == "Moved to the office"

    def test_changing_only_a_users_permissions_is_audited(self, admin_client, make_user, company_a):
        from django.contrib.auth.models import Group

        ana = make_user(Role.SHIFT_LEADER, email="ana@example.com")
        group = Group.objects.create(name="Server admins")
        response = admin_client.post(
            reverse("admin:core_user_change", args=[ana.pk]),
            {
                "email": "ana@example.com",
                "language": "sq",
                "company": str(company_a.pk),
                "role": Role.SHIFT_LEADER,
                "is_active": "on",
                "is_staff": "on",
                "groups": [group.pk],
                "date_joined_0": "2026-12-18",
                "date_joined_1": "08:00:00",
                "audit_reason": "Runs the server now",
            },
        )
        assert response.status_code == 302, response.content
        entry = AuditLog.objects.get()
        assert (entry.before["is_staff"], entry.before["groups"]) == (False, [])
        assert (entry.after["is_staff"], entry.after["groups"]) == (True, [group.pk])
        assert entry.reason == "Runs the server now"

    def test_adding_a_user_is_audited(self, admin_client, company_a):
        response = admin_client.post(
            reverse("admin:core_user_add"),
            {
                "email": "new@example.com",
                "company": str(company_a.pk),
                "role": Role.OFFICE,
                "usable_password": "false",
                "audit_reason": "New office clerk",
            },
        )
        assert response.status_code == 302, response.content
        entry = AuditLog.objects.get()
        assert (entry.action, entry.before, entry.reason) == ("create", None, "New office clerk")
        assert entry.after["email"] == "new@example.com"

    def test_users_and_companies_are_deactivated_not_deleted(
        self, admin_client, make_user, company_a
    ):
        ana = make_user()
        for url in (
            reverse("admin:core_user_delete", args=[ana.pk]),
            reverse("admin:core_company_delete", args=[company_a.pk]),
        ):
            assert admin_client.post(url, {"post": "yes"}).status_code == 403


def test_a_password_reset_by_email_is_audited(csrf_client, make_user):
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    ana = make_user(email="ana@example.com")
    csrf_client.get(reverse("auth-csrf"))
    response = csrf_client.post(
        reverse("auth-password-reset-confirm"),
        {
            "uid": urlsafe_base64_encode(force_bytes(ana.pk)),
            "token": default_token_generator.make_token(ana),
            "new_password": "Nje-fjalekalim-i-ri-77",
        },
        format="json",
        HTTP_X_CSRFTOKEN=csrf_client.cookies["csrftoken"].value,
    )
    assert response.status_code == 204
    entry = AuditLog.objects.get()
    assert (entry.actor, entry.action, entry.object_id) == (ana, "update", str(ana.pk))
    assert entry.reason == "Password reset by email link"
    assert entry.before is None and entry.after is None


class TestReadEndpoint:
    def test_lists_the_history_of_one_object_newest_first(self, make_user, company_a):
        admin = make_user(Role.ADMIN)
        first = audit.record(admin, "update", company_a, {"name": "a"}, {"name": "b"}, reason="one")
        second = audit.record(
            admin, "update", company_a, {"name": "b"}, {"name": "c"}, reason="two"
        )
        audit.record(admin, "update", admin, reason="another object")
        client = APIClient()
        client.force_authenticate(admin)

        response = client.get(audit_url(company_a))

        assert response.status_code == 200
        body = response.json()["results"]
        assert [e["id"] for e in body] == [str(second.pk), str(first.pk)]
        assert body[0] == {
            "id": str(second.pk),
            "created_at": body[0]["created_at"],
            "action": "update",
            "actor": admin.pk,
            "actor_label": admin.email,
            "object_type": "core.company",
            "object_id": str(company_a.pk),
            "object_repr": "Fabrika A",
            "before": {"name": "b"},
            "after": {"name": "c"},
            "reason": "two",
        }

    def test_other_companies_entries_are_not_shown(
        self, make_user, company_a, company_b, django_user_model
    ):
        theirs = django_user_model.objects.create_user(
            "b@example.com", company=company_b, role=Role.ADMIN
        )
        audit.record(theirs, "update", company_b, reason="theirs")
        client = APIClient()
        client.force_authenticate(make_user(Role.ADMIN))
        assert client.get(audit_url(company_b)).json()["results"] == []

    def test_needs_the_capability_for_that_kind_of_record(self, make_user, company_a):
        audit.record(make_user(Role.ADMIN), "update", company_a, reason="r")
        for role in (Role.OWNER, Role.OFFICE, Role.SHIFT_LEADER):
            client = APIClient()
            client.force_authenticate(make_user(role))
            assert client.get(audit_url(company_a)).status_code == 403, role

    def test_object_filter_is_required_and_checked(self, make_user, company_a):
        client = APIClient()
        client.force_authenticate(make_user(Role.ADMIN))
        base = reverse("audit-log")
        assert client.get(base).status_code == 400
        assert client.get(f"{base}?object_type=core.company").status_code == 400
        assert client.get(f"{base}?object_id={company_a.pk}").status_code == 400
        # Not a model, or a model whose history has no reader yet.
        assert client.get(f"{base}?object_type=nope.nope&object_id=1").status_code == 400
        assert client.get(f"{base}?object_type=scoping_app.widget&object_id=1").status_code == 400

    def test_equal_timestamps_do_not_repeat_or_skip_across_pages(
        self, make_user, company_a, monkeypatch
    ):
        admin = make_user(Role.ADMIN)
        instant = timezone.now()
        monkeypatch.setattr(timezone, "now", lambda: instant)  # the same instant for all
        for n in range(55):
            audit.record(admin, "update", company_a, reason=f"r{n}")
        client = APIClient()
        client.force_authenticate(admin)
        first = client.get(audit_url(company_a)).json()
        second = client.get(first["next"]).json()
        ids = [e["id"] for e in first["results"] + second["results"]]
        assert len(ids) == len(set(ids)) == 55
        assert ids == [str(pk) for pk in sorted((i for i in ids), reverse=True)]

    def test_is_paged(self, make_user, company_a):
        admin = make_user(Role.ADMIN)
        for n in range(55):
            audit.record(admin, "update", company_a, reason=f"r{n}")
        client = APIClient()
        client.force_authenticate(admin)
        first = client.get(audit_url(company_a)).json()
        assert (first["count"], len(first["results"])) == (55, 50)
        assert first["results"][0]["reason"] == "r54"
        assert [e["reason"] for e in client.get(first["next"]).json()["results"]] == [
            f"r{n}" for n in range(4, -1, -1)
        ]

    def test_uuid_ids_match_in_any_case(self, make_user, company_a):
        audit.record(make_user(Role.ADMIN), "update", company_a, reason="r")
        client = APIClient()
        client.force_authenticate(make_user(Role.ADMIN, email="admin2@example.com"))
        base = f"{reverse('audit-log')}?object_type=core.company&object_id="
        response = client.get(base + str(company_a.pk).upper())
        assert [e["reason"] for e in response.json()["results"]] == ["r"]
        # Not a UUID, for a model whose ids are: an error, not an empty history.
        assert client.get(base + "not-a-uuid").status_code == 400

    def test_entries_cannot_be_written_through_the_api(self, make_user, company_a):
        entry = audit.record(make_user(Role.ADMIN), "update", company_a, reason="r")
        client = APIClient()
        client.force_authenticate(make_user(Role.ADMIN, email="admin2@example.com"))
        url = audit_url(company_a)
        assert client.post(url, {"reason": "x"}, format="json").status_code == 405
        assert client.put(url, {"reason": "x"}, format="json").status_code == 405
        assert client.patch(url, {"reason": "x"}, format="json").status_code == 405
        assert client.delete(url).status_code == 405
        entry.refresh_from_db()
        assert entry.reason == "r"


def test_every_audit_reader_is_a_real_model() -> None:
    from django.apps import apps

    # A typo in a label would only show up as a 400 for the screen that needs it.
    for label in audit.READ_CAPABILITY:
        apps.get_model(label)
