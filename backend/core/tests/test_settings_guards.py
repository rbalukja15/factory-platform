import os
import subprocess
import sys

from django.conf import settings


def test_empty_secret_key_refuses_to_start() -> None:
    env = {**os.environ, "DJANGO_SECRET_KEY": " "}
    result = subprocess.run(
        [sys.executable, "-c", "import config.settings.base"],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode != 0
    assert "ImproperlyConfigured: DJANGO_SECRET_KEY is empty" in result.stderr


def test_cache_uses_its_own_redis_database() -> None:
    # The cache's clear() empties its whole database; it must not be the queue's.
    from config.settings.base import _redis_db

    assert _redis_db("redis://redis:6379/0", 1) == "redis://redis:6379/1"
    assert _redis_db("redis://:pw@redis:6379", 1) == "redis://:pw@redis:6379/1"
