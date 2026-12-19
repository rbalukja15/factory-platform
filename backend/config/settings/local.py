from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"])
# `next dev` on :3000 forwards /api/ here (frontend/src/proxy.ts) and says which
# host the browser asked for, so CSRF checks and emailed links use :3000. Only in
# development: in production Caddy sets Host itself.
USE_X_FORWARDED_HOST = True

INGEST_REQUIRE_HTTPS = env.bool("INGEST_REQUIRE_HTTPS", default=False)
