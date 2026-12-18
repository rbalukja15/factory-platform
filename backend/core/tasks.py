from celery import shared_task


@shared_task
def ping() -> str:
    """Smoke test for the worker: `celery -A config call core.tasks.ping`."""
    return "pong"
