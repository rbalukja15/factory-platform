from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user from the first migration, so it can grow without swapping models.

    Email login, company and role arrive with M1-2 (spec section 3.1).
    """
