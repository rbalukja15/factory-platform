# Factory platform

Operations app for the factory: workforce first (attendance, shifts, pay), then scrap intake, production, orders and deliveries.

See CLAUDE.md and docs/.

- `backend/`: Django + DRF API ([backend/README.md](backend/README.md))
- `frontend/`: Next.js PWA ([frontend/README.md](frontend/README.md))
- `infra/`: Docker Compose and Caddy for the whole stack, local and production ([infra/README.md](infra/README.md))

## Pull requests

Every push to a ready (non-draft) pull request is reviewed by the ponytail-review skill (`.github/workflows/review.yml`). It keeps one report comment on the PR and edits it in place on each push. It needs the `CLAUDE_CODE_OAUTH_TOKEN` repository secret and skips itself when that is missing.
