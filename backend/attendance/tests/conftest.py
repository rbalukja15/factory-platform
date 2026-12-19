import pytest


@pytest.fixture
def admin_client(client, django_user_model, company_a):
    superuser = django_user_model.objects.create_superuser(
        "root@example.com", password="x", company=company_a
    )
    client.force_login(superuser)
    return client
