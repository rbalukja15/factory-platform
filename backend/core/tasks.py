from urllib.parse import urlencode

from celery import shared_task
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


@shared_task
def ping() -> str:
    """Smoke test for the worker: `celery -A config call core.tasks.ping`."""
    return "pong"


# In the user's own language. Plain text: it has to work in every mail app.
_RESET_EMAIL = {
    "sq": (
        "Rivendosni fjalëkalimin",
        "Përshëndetje,\n\n"
        "Dikush kërkoi të rivendosë fjalëkalimin e llogarisë suaj ({email}).\n"
        "Hapni këtë lidhje për të zgjedhur një fjalëkalim të ri:\n\n{link}\n\n"
        "Lidhja punon vetëm një herë dhe skadon pas {days} ditësh.\n"
        "Nëse nuk e kërkuat ju, injorojeni këtë email: fjalëkalimi nuk ndryshon.\n",
    ),
    "en": (
        "Reset your password",
        "Hello,\n\n"
        "Someone asked to reset the password of your account ({email}).\n"
        "Open this link to choose a new password:\n\n{link}\n\n"
        "The link works once and expires after {days} days.\n"
        "If this wasn't you, ignore this email: your password stays the same.\n",
    ),
}


# A mail server that is briefly down gets three more tries; resending is safe.
@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=3)
def send_password_reset_email(user_id: int, site_url: str) -> None:
    """Email a one-time reset link to the app's /reset-password page.

    The token is made here, in the worker, so it never sits in the broker.
    Safe to repeat: a second run sends a second link and both stay valid until
    the password changes.
    """
    from django.conf import settings

    user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return
    query = urlencode(
        {
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": default_token_generator.make_token(user),
        }
    )
    link = f"{site_url.rstrip('/')}/reset-password?{query}"
    subject, body = _RESET_EMAIL.get(user.language, _RESET_EMAIL["sq"])
    days = max(1, settings.PASSWORD_RESET_TIMEOUT // 86400)
    send_mail(subject, body.format(email=user.email, link=link, days=days), None, [user.email])
