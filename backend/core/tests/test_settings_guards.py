import os
import subprocess
import sys

from django.conf import settings


def test_empty_secret_key_refuses_to_start() -> None:
    env = {**os.environ, "DJANGO_SECRET_KEY": " "}
    result = subprocess.run(  # noqa: S603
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
