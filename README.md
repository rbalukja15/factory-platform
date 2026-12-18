# Factory platform

Operations app for the factory: workforce first (attendance, shifts, pay), then scrap intake, production, orders and deliveries.

See CLAUDE.md and docs/.

- `backend/`: Django + DRF API ([backend/README.md](backend/README.md))
- `frontend/`: Next.js PWA ([frontend/README.md](frontend/README.md))
- `infra/`: Docker Compose and Caddy for the whole stack, local and production ([infra/README.md](infra/README.md))

## Pull requests

CI (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`, in three jobs that are required checks on `main`:

- **backend**: ruff lint and format, mypy, missing migrations, `frontend/openapi.yaml` up to date, pytest on PostgreSQL 16
- **frontend**: ESLint, `tsc`, API types up to date with `openapi.yaml`, Vitest, `next build` (needs Google Fonts)
- **infra**: `docker compose config` for the local and production files, `caddy validate` on the Caddyfile

Dependabot (`.github/dependabot.yml`) opens weekly update PRs for uv, npm, GitHub Actions and the Docker images.

Every push to a ready (non-draft) pull request is reviewed by the ponytail-review skill (`.github/workflows/review.yml`). It keeps one report comment on the PR and edits it in place on each push. It needs the `CLAUDE_CODE_OAUTH_TOKEN` repository secret and skips itself when that is missing.
