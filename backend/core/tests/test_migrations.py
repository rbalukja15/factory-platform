"""Migration 0003 turns usernames into email logins without losing anyone (M1-2)."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [("core", "0002_company")]
AFTER = [("core", "0003_user_email_role")]


def migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


@pytest.mark.django_db(transaction=True)
def test_0003_gives_everyone_a_unique_email_and_goes_back() -> None:
    old = migrate(BEFORE).get_model("core", "User")
    for username, email, superuser in [
        ("mario", "", True),  # createsuperuser without an email
        ("Ana", "Ana@Fabrika.al", False),
        ("ana2", "ana@fabrika.al", False),  # same address, other case
        ("Bob", "", False),
        ("bob", "", False),  # usernames are case-sensitive
        ("dan", "", False),
        ("zed", "DAN@users.invalid", False),  # a real email equal to dan's fallback
    ]:
        old.objects.create(username=username, email=email, is_superuser=superuser)

    try:
        new = migrate(AFTER).get_model("core", "User")
        rows = {(u.email, u.role) for u in new.objects.all()}
        dan = new.objects.get(first_name="", email__startswith="dan-")
        bob_ids = sorted(new.objects.filter(email__startswith="bob").values_list("pk", flat=True))
        assert rows == {
            ("mario@users.invalid", "admin"),
            ("ana@fabrika.al", "shift_leader"),
            ("ana2@users.invalid", "shift_leader"),
            ("bob@users.invalid", "shift_leader"),
            (f"bob-{bob_ids[1]}@users.invalid", "shift_leader"),
            (f"dan-{dan.pk}@users.invalid", "shift_leader"),
            ("dan@users.invalid", "shift_leader"),  # zed keeps the address they had
        }

        back = migrate(BEFORE).get_model("core", "User")
        assert sorted(back.objects.values_list("username", flat=True)) == sorted(
            new_email for new_email, _ in rows
        )
    finally:
        migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())
