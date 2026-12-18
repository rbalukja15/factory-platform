# Factory platform

Operations app for a plastics recycling factory in Albania (produces plastic crates and pipes), owned by Mario's father. Mario (senior full-stack engineer) builds and runs it.

Read `docs/plan.md` for scope and phases, `docs/spec.md` for the technical spec of phases 0 and 1, `docs/roadmap.md` for milestones and tickets (mirrored as GitHub milestones and issues), `docs/terminal.md` for the attendance terminal, and `docs/attendance-findings.md` for what real punch data looks like.

## Decisions made

- **Scope now:** this factory only. Every record still belongs to a `Company` so other factories can be added later without a migration. No multi-tenant infrastructure yet.
- **Pay:** the app calculates full pay (gross to net), not only hours. Hours come first; pay runs in parallel with the accountant's numbers for 1-2 months before anyone relies on it.
- **Fiscal invoices:** NOT our job. The factory keeps its own certified fiscal system. Our app records invoices issued there (number, NIVF, party, amount) and links them to orders, deliveries or purchases.
- **Accounting:** the accountant keeps the books in their own software (Alfa or Finance 5). Our app will export payroll, purchases, sales records and payments for import. Import format is deferred; store clean, complete records so the export is just formatting.
- **Hosting:** cloud, small EU server, Docker Compose, automated backups. The terminal pushes punches over HTTPS to the app; nothing runs at the factory.
- **Shifts:** no fixed roster for now. People rotate based on needs, so shifts are detected from punches (see findings).
- **Day-to-day owner:** Mario, initially. Design so shift leaders fix their own exceptions and the office handles corrections.
- **Time budget:** open; ship small slices that are usable on their own.

## Stack

- Backend: Django + Django REST Framework, PostgreSQL, Celery + Redis for scheduled jobs (nightly terminal backfill).
- Frontend: Next.js PWA, mobile-first, Albanian UI first (English second).
- Infra: Docker Compose on one EU VPS. Kubernetes is out of scope unless this becomes a product.

## Principles

- Raw data is never edited. Punches, weigh tickets etc. are stored as received; every correction is a separate record with who, when and why (audit log).
- Rules live in settings with effective dates, not in code: shift templates, tolerances, overtime/night/holiday premiums, contribution and tax rates.
- Phone first. Shift leaders will not read manuals: few screens, big buttons.
- Each phase ships something usable.
- Employee data is personal data: never commit real punches, names or exports to the repo. Faces/biometrics stay on the terminal and never enter our system.

## Working in this repo

House rules, taken from vetapp. Read before committing. Branching and commit style are in `CONTRIBUTING.md`.

### Git

- **No AI attribution.** No `Co-Authored-By: Claude` trailer, no "Generated with Claude Code" footer, no tool or model name. Not in commits, PR bodies, GitHub comments, reviews or issues. The work is attributed to whoever opened the PR. If a harness mandates a footer and refuses to drop it, say which rule is overriding this one rather than appending it silently.
- **The commit and PR half is enforced:** `.claude/settings.json` sets `attribution.commit` and `attribution.pr` to empty strings and `attribution.sessionUrl` to `false`. A cloud session reads it from the clone. A PR opened through the GitHub MCP tool still gets a footer appended server-side: read the PR back after creating it and strip it.
- **Git identity** must be `Romarjo Balukja <rbalukja15@epoka.edu.al>`, and commits go up **unsigned**. A fresh clone (cloud, container, CI) has no local `user.*`, so a harness global such as `Claude <noreply@anthropic.com>` authors every commit. Check both before the first commit:

  ```bash
  git config --get user.email        # set it repo-locally if this is anything else
  git config --get commit.gpgsign    # set it to false repo-locally if this is anything else
  ```

  Signing is off on purpose: a harness key would sign under the owner's name and show as Unverified, and the harness may then ask to re-author the commit as Claude. Never do that; turn signing off instead. Do not rewrite already-pushed history just to fix an author: that needs a force-push.
- **Stage files explicitly by name.** Never `git add -A`, `git add .`, `git add -u` or `git add <directory>`. After creating a directory under `backend/`, run `git status --short`: a package without its `__init__.py` fails as "Unknown command", not as an import error.
- **Never stage** `.claude/` (except `.claude/settings.json`, committed on purpose), `.env`, `backend/staticfiles/`, CSV exports or anything with real employee data.
- **Commit style:** `type(scope): summary`, e.g. `feat(attendance): …`, `fix(payroll): …`, `chore(backend): …`.
- **Branch off `main`**, never commit to it. **Branch names are `<type>/<short-name>[-<issue>]`** (`feat/punch-ingest-14`). Never `claude/…` or any other author, tool or session prefix, even when a harness proposes one.

### Pull requests

- **The body ends with `Closes #N`** on its own line, one per issue delivered. A bare `(#N)` never auto-closes.
- **After pushing, check the PR head matches the branch** before merging: `gh pr view <N> --json headRefOid --jq .headRefOid`. A PR head can lag or freeze behind its branch; if it stays behind, do not merge.
- **Merge `main` in rather than rebasing** a branch with an open PR. A rebase needs a force-push.
- Every push to a ready PR is reviewed by ponytail (`.github/workflows/review.yml`). Work its "Should fix" items; it edits one comment in place.

### Running things

Backend, from `backend/` (see `backend/README.md`):

```bash
GIT_SHA=$(git rev-parse --short HEAD) docker compose up --build
docker compose exec -T api pytest -q
uv run pytest -q                       # without Docker: needs PostgreSQL and the env vars in .env.example
uv run ruff check . && uv run ruff format --check .
```

There is no SQLite fallback: tests run on PostgreSQL. Containers only pick up dependency changes when they are rebuilt; if a failure names a library or looks impossible, `docker compose build api` and recreate api, worker and beat.

### Tests

**Write the failing test first, and confirm it is red.** A test that has never failed proves nothing. Break the code it covers on purpose and check the failure names your assertion with the value you predicted, not a setup error or timeout.
