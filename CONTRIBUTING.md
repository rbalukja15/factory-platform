# Contributing

## Branching

- `main` is always deployable.
- Branch off `main`; never commit to it directly.
- Branch names are **`<type>/<short-name>[-<issue>]`**:
  - `<type>` is the Conventional Commit type of the work, from the table below
    (`feat`, `fix`, `docs`, `refactor`, `chore`, `ci`, `test`, `perf`), plus two
    that exist only as branch prefixes: `security` for hardening batches and
    `ux` for design-only tweaks.
  - `<short-name>` is two to five kebab-case words that say what the branch
    changes: `feat/backend-scaffold-1`, `feat/punch-ingest-14`,
    `fix/night-shift-pairing-21`, `docs/factory-rules-12`.
  - `-<issue>` is the number of the issue the branch delivers, when there is
    one. It is a reading aid only — the PR body still needs `Closes #N`.
  - No author, tool, or session prefixes (`claude/…`, `<name>/…`), no dates, no
    random suffixes. A branch is named for its change so `git branch -r` reads
    like a changelog.
- Open a pull request against `main`. CI must be green before merge.

## Commit messages — Conventional Commits

We use [Conventional Commits](https://www.conventionalcommits.org/), so a
later release script can decide version bumps from history.

```
<type>(<scope>): <subject>

<optional body>

<optional footer, e.g. BREAKING CHANGE: …>
```

### Types

| Type        | When to use                                              | Bumps    |
|-------------|----------------------------------------------------------|----------|
| `feat`      | New user-visible feature                                 | minor    |
| `fix`       | Bug fix                                                  | patch    |
| `perf`      | Performance improvement                                  | patch    |
| `refactor`  | Internal change with no behavior difference              | patch    |
| `docs`      | Docs only                                                | patch    |
| `test`      | Tests only                                               | patch    |
| `chore`     | Tooling, deps, CI, build                                 | patch    |
| `style`     | Formatting only                                          | patch    |
| `build`     | Build system / Dockerfile changes                        | patch    |
| `ci`        | CI workflow changes                                      | patch    |
| `feat!:`    | Breaking change (any type with `!` after the colon)      | **major**|

Add `BREAKING CHANGE: <description>` in the body for clarity when breaking.

### Examples

```
feat(attendance): store raw terminal pushes before parsing
fix(shifts): pair a 06:00 punch with the previous night shift
chore(deps): bump django to 5.2.10
feat!(api): move endpoints under /api/v1/

BREAKING CHANGE: callers must update the base URL.
```

### Scopes (suggested)

`backend`, `frontend`, `infra`, `core`, `auth`, `people`, `attendance`,
`shifts`, `timesheets`, `leave`, `payroll`, `i18n`, `ci`, `docker`, `docs`. Use whatever is clearest — scope is optional.

## Code style

- **Python**: ruff (lint and format) as configured in `backend/pyproject.toml`.
  Type hints welcome.
- **Translations**: Albanian first. Every user-facing string goes through i18n
  with both `sq` and `en` updated.
- **Personal data**: never commit real punches, names or exports. Fixtures are
  synthetic.

## Tests

- Backend: tests live in each app's `tests/` package and run on PostgreSQL:
  `docker compose exec -T api pytest -q` from `backend/`, or `uv run pytest -q`.
- Pay calculation, shift detection, ingestion and permissions must have tests.

### Prove the test can fail

A test that cannot go red is worse than no test: it reports coverage you do not
have. Before you call a test done, break the code it covers on purpose and watch
it fail. More than one test here has shipped green against the very bug it was
named for — usually because the expected value was also reachable some other
way (insertion order, a rounding that divides evenly, a string that appears
elsewhere on the page).

**Redness is not the signal.** A control that fails on setup, a missing element,
or a timeout is a *void* run, not a red one. Read the failure and check three
things:

1. it names the assertion you are testing, by line;
2. the received value is the one you predicted from the broken code
   (`00:00`, `999.00`, `[1, 2, 3]`) — not a timeout;
3. nothing else in the file reddens. If it does, you changed more than you meant
   to.

Grep the run for `Expected|Received`, not `passed|failed`.

**Commit before you run a control.** Reverting the change under test with
`git checkout --` destroys uncommitted work, and the control still goes red, so
nothing looks wrong until you notice the commit contains only the test. Check
`git show --stat` against your commit message.
