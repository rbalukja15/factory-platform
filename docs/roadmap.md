# Roadmap: milestones and tickets

Source of truth for the GitHub milestones and issues (created from this file). Tickets reference sections of `docs/spec.md`. Each milestone ends with something usable or verifiable.

Labels: `backend`, `frontend`, `infra`, `data`, `needs-input` (waiting on the factory or the accountant).

## December dry run
Goal: have the capture path live on real punches before counting starts on 1 January, so January cannot be lost, and check shift detection on December by 8 January, before any January results are relied on (no one relies on them before the first month close).

Dates:
- 24 December: decide whether the server will be up in time, or take the fallback below
- 28 December: capture path live (push, or December imported by CSV)
- 8 January: December check done with the factory (M3-2, D-1); the milestone is due

Done when (by 8 January): every scan from 1 December to 31 December is in the app, and the factory has confirmed detected shifts for 10-15 people over one week (or every mismatch has a fix or a test case). Scans arrive by live push from the day it is switched on and by CSV import before that; on the CSV route, the days after the 28 December import come in with the re-import after 31 December. 28 December is the date the capture path must be live, not the date December is complete.

This milestone borrows tickets from the milestones below; on GitHub they sit in this milestone, and their titles keep their original numbers:
- By 28 December: D-2 counting start date, M0-5 production server, M0-6 backups and monitoring, M1-4 employees, M2-1 device, M2-2 real payload, M2-3a raw ingest endpoint, M2-3b parser, M2-4 employee matching, M2-7 import December, M2-8a terminal pushing live
- By 8 January: M3-1 synthetic fixtures, M3-2 detection core, D-1 below
- Can wait for January: M2-5 VPN, M2-6 nightly backfill and M2-8b, because push plus the import covers the gap

Order for the 28 December list: D-2 and M1-4, then M0-5 and M0-6, then M2-1 and M2-3a (deployed), then M2-2 (capture real payloads with it), then M2-3b and M2-4, then M2-7, then M2-8a. M2-7 (CSV import) needs D-2, M1-4 and M2-4 and runs on the production server, so M0-5 and M0-6 come first; it does not need the server to be public. M0-6 must be in place before any real punches are stored on the server, by push or by import.

If push is not live by 28 December, nothing is lost: import all of December by CSV (M2-7), repeating the import after 31 December so the last days are included, run D-1 on it, and switch the terminal to live push in January. January punches stay on the terminal until then, and the monthly safety copy covers its limited memory.

### D-2 Add the counting start date to Company
Labels: backend
M1-1 built `core.Company` before this was decided, so add the field now: `counting_starts_on` (date), set to 2027-01-01 for the factory, editable by admin and audited. Spec §3.1.

**Acceptance criteria**
- Migration adds the field; the factory's company has 2027-01-01
- Changing it is audited
- Exists before M2-7 imports December
- One rule for every later ticket: nothing before `counting_starts_on` is stored as a shift, exception, timesheet day or pay line. Punches before it stay stored unchanged. Only D-1 runs the detection core on them, in memory, for its report

### D-1 Check December detection with the factory
Labels: data, needs-input
Run the detection core on December's real punches and check the result with the factory by 8 January. Pick one week and 10-15 people across all shifts (morning, afternoon, night, day group, at least one person who changed shift). Show their detected shifts (start, end, type, hours, flags) with a management command that runs the detection core on the imported punches and exports a table for the chosen week and people (no screen; the export stays outside the repo), and go through them with Mario's father or a shift leader.

**Acceptance criteria**
- Every person-day checked is marked correct or wrong, with the real answer for wrong ones
- Each mismatch becomes a detection rule fix or a new synthetic scenario in M3-1
- Findings added to `docs/attendance-findings.md` without names or real punches
- Decision recorded by 8 January: is detection good enough to rely on for January, or what must change first
- The export and the marked-up sheet stay outside the repo; they hold real names and punches
- The export is copied off the production server over SSH for the review and deleted from both places once the findings are written up

Depends on D-2, M1-4, M2-4, M2-7 and M3-2.

Book the review day with the factory before 28 December: over the new year the people who know the shifts may not be available.

## M0 · Project setup
Goal: a running skeleton locally and on the server, with CI, so every later ticket ships to production in small steps.
Done when: `docker compose up` runs the stack locally; a push to `main` deploys a hello page at the production domain over HTTPS.

### M0-1 Scaffold backend (Django + DRF)
Labels: backend
Create `backend/` with a Django project (`config/`), split settings (base/local/production) from environment variables, DRF, drf-spectacular, Celery wired to Redis, `/api/health` endpoint, and pytest with a PostgreSQL test database.

**Acceptance criteria**
- `backend/` runs with `docker compose up` and serves `/api/health` returning OK and the git SHA
- `/api/schema/` serves the OpenAPI schema
- `pytest` passes with at least one test
- ruff configured; settings read everything secret from env

### M0-2 Scaffold frontend (Next.js PWA)
Labels: frontend
Create `frontend/` with Next.js (App Router, TypeScript), next-intl with `sq` default and `en`, a PWA manifest and icons, a base mobile layout, and an API client generated from the OpenAPI schema.

**Acceptance criteria**
- Home page renders in Albanian and English
- Lighthouse marks it installable as a PWA
- `npm run lint`, type check and build pass

### M0-3 Docker Compose and Caddy
Labels: infra
`infra/docker-compose.yml` with caddy, api, worker, beat, web, db (PostgreSQL 16), redis. Caddy serves the web app at `/` and proxies `/api/` and `/admin/` to Django, with automatic HTTPS in production. `.env.example` documents every variable.

**Acceptance criteria**
- One command starts the full stack locally
- Same compose file (with an override) runs in production
- No secrets committed

### M0-4 CI pipeline
Labels: infra
GitHub Actions: backend lint, type check (lenient), tests with a PostgreSQL service; frontend lint, type check, build. Dependabot for pip, npm and Actions.

**Acceptance criteria**
- CI runs on every PR and on `main`
- A failing test blocks the merge (branch protection on `main`)

### M0-5 Production server and deploy
Labels: infra, needs-input
Provision a small EU VPS, domain and DNS, Docker, firewall (only 80/443/SSH), non-root deploy user. Deploy job: build images, push to GHCR, SSH, `docker compose pull && up -d`, run migrations, with a manual approval step.

**Acceptance criteria**
- Push to `main` (after approval) deploys to production
- `https://<domain>/api/health` reports the deployed SHA
- Input needed: domain name and hosting account

### M0-6 Backups and monitoring
Labels: infra
Nightly encrypted `pg_dump` copied off the server (30 daily, 12 monthly), Sentry for backend and frontend, uptime check on `/api/health`. Document the restore procedure in `docs/operations.md`.

**Acceptance criteria**
- A backup from the previous night exists off-server
- A restore into a fresh database has been tested once and documented
- A deliberate error appears in Sentry

## M1 · Foundation
Goal: people can log in with the right role, and the app knows the company and its employees.
Done when: the owner, office and a shift leader can log in on their phones and see the employee list in Albanian.

### M1-1 Company model and scoped querysets
Labels: backend
`core.Company` (name, nipt, timezone, locale) and an abstract base model with company FK, UUID pk and timestamps. A shared manager/queryset helper that always filters by the request user's company. Spec §3.

**Acceptance criteria**
- All business models inherit the base model
- A test proves a user of company A cannot read records of company B through any API endpoint
- Company time zone defaults to Europe/Tirane

### M1-2 Users, roles and login
Labels: backend, frontend
Custom user with email login and role (`owner`, `office`, `shift_leader`, `admin`). Session auth with CSRF on the same origin. Login/logout/me endpoints and screens. DRF permission classes per role following spec §9.

**Acceptance criteria**
- Each role sees only what the permissions table allows (tested per endpoint)
- Login works on a phone browser and in the installed PWA
- Password reset by email or admin

### M1-3 Audit log service
Labels: backend
`AuditLog` model and an `audit.record(actor, action, obj, before, after, reason)` service used by every write that changes business data. Read endpoint filtered by object. Spec §3.1.

**Acceptance criteria**
- Corrections, resolutions, approvals and settings changes all create audit entries with a reason
- Audit entries cannot be edited or deleted through the API or admin

### M1-4 Employees
Labels: backend, frontend
`people.Employee` with external_no (terminal employee number), names, status, dates, department, shift-worker flag. List, detail and edit screens for the office. CSV import for the first load. Spec §3.2.

**Acceptance criteria**
- external_no is unique per company
- Office can create, edit and deactivate employees; every change is audited
- Initial employee list imported from a CSV (not committed)

### M1-5 Settings screens
Labels: backend, frontend
Shift templates (seed M, A, N, D), detection tolerances and public holidays, all versioned with effective dates and editable by admin. Spec §3.4, §3.5.

**Acceptance criteria**
- Changing a setting creates a new version from a chosen date; old versions stay
- Seeded holidays for the current year

### M1-6 Collect factory rules
Labels: needs-input
Get from the factory and the accountant: official shift times and paid breaks, lateness tolerance, overtime definition, team/shift leader organisation, the 7 enrolled people who do not punch, public holiday list. Record answers in `docs/plan.md` and the settings.

**Acceptance criteria**
- Every **(confirm)** item in spec §3-§9 related to hours has an answer

## M2 · Punch ingestion
Goal: every punch from the terminal lands in the app, live, with gaps filled automatically.
Done when: punches appear in the app within a minute of a scan, and a nightly backfill reports zero missing events for a week.

### M2-1 Device model and health page
Labels: backend, frontend
`attendance.Device` with a hashed ingest token (generate/rotate from admin), last_event_at, last_backfill_at. Health page: last event, events today, parse errors, last backfill result. Spec §3.3.

**Acceptance criteria**
- Admin can create a device and see its ingest URL once
- Health page shows live counts

### M2-2 Capture a real push payload
Labels: data, needs-input
Configure the terminal's HTTP Listening slot to a temporary HTTPS endpoint (the deployed raw ingest endpoint from M2-3a, which only stores raw bodies), scan a face, and save the payload. Anonymise it into a test fixture.

**Acceptance criteria**
- The saved payload shows whether it carries `serialNo` and uses the same time format as the CSV from `tools/check_hikvision.py` (decides the dedupe key in M2-7)
- At least one real payload per event type seen (75, 104, door events) stored as anonymised fixtures in `backend/attendance/tests/fixtures/`

### M2-3a Raw ingest endpoint
Labels: backend
`POST /api/ingest/hikvision/<token>/`: validate the device token, store the body as RawEvent first, respond 200 fast. No parsing yet: this is what M2-2 uses to capture real payloads. Spec §4.1.

**Acceptance criteria**
- Every accepted request is stored as a RawEvent exactly as received, including malformed bodies
- Endpoint rejects unknown tokens and plain HTTP
- Raw event count per day shows on the device health page (M2-1)

### M2-3b Parse pushed events into punches
Labels: backend
Celery task that parses RawEvents into Punch with the dedupe constraints, built against the real payloads from M2-2. Non-person events stay RawEvent only. Spec §4.1.

**Acceptance criteria**
- Parsing the M2-2 fixtures creates the expected Punch rows
- Posting the same event twice creates one Punch
- Decide whether image parts of a pushed body are dropped before storing (faces stay on the terminal, and RawEvent is never purged); until then M2-3a stores whole bodies up to `INGEST_MAX_BODY_BYTES`
- A body that cannot be parsed is shown as a parse error on the health page, never lost
- RawEvents received before the parser existed (from M2-2 onwards) can be re-parsed with one command, idempotently

### M2-4 Employee matching
Labels: backend
Match punches to employees on external_no; unknown numbers create a draft Employee and an `unknown_employee` exception. Spec §4.3.

**Acceptance criteria**
- Unknown number produces exactly one draft employee and one open exception
- Completing the employee re-links existing punches

### M2-5 VPN to the factory network
Labels: infra, needs-input
Set up WireGuard between the server and the factory LAN: on the router if it supports it, otherwise a small always-on box at the factory. Restrict the tunnel to the terminal's address.

**Acceptance criteria**
- The server can reach `http://192.168.168.27/ISAPI/System/deviceInfo` through the tunnel
- Nothing else on the factory LAN is reachable from the server
- Input needed: router model and access

### M2-6 Nightly backfill job
Labels: backend
Celery beat task per device: ISAPI AcsEvent search over the last 48 h, pages of 30, Digest auth from env secrets, idempotent insert, result stored on the device. Alert if the device is unreachable for 24 h. Spec §4.2.

**Acceptance criteria**
- Running it twice in a row inserts nothing the second time
- Events missed by push (simulated by disabling push) are filled
- Result visible on the health page

### M2-7 Import punches from a start date
Labels: backend, data
Counting starts on 1 January 2027; the dry run needs December first. Management command that pulls every event from a given start date from the terminal (ISAPI AcsEvent), or imports a punches CSV produced by `tools/check_hikvision.py`.

**Acceptance criteria**
- Start date is a parameter: 1 December for the dry run, 1 January for real counting
- On the fallback route (push not live in December), run the import again after 31 December so the last days of December are included
- For the dry run, use the CSV route (`tools/check_hikvision.py` run at the factory, the CSV kept outside the repo): pulling over ISAPI from the server needs the VPN (M2-5), which comes in January
- December punches are kept unchanged and never counted: timesheets and pay only include days on or after `Company.counting_starts_on` (1 January 2027), see M4-1
- Import is idempotent and marks events as `manual_import`
- The CSV from `tools/check_hikvision.py` carries the terminal's `serialNo`; if the push payload carries it too (confirmed in M2-2), imported and pushed events share the `(device, serial_no)` key, otherwise both routes use the fallback key. A test with the same event from both routes proves re-importing a period already received by push creates no new punch
- The CSV (it holds names and card numbers) is copied to the server over SSH, imported, then deleted; names and card numbers are not logged
- Runs on the production server (never on a laptop, since the punches are real personal data), after D-2, M1-4, M2-4 and M0-6
- Imported punches match a count taken on the terminal for the same period
- Until the backfill job runs, export a monthly safety copy with `tools/check_hikvision.py` (kept outside the repo) so the terminal's limited event memory cannot lose January

### M2-8a Switch the terminal to live push
Labels: infra, needs-input
Point one HTTP Listening slot at the production ingest URL over HTTPS. Part of the December dry run.

**Acceptance criteria**
- Push is live; then re-run the CSV import (M2-7) from 1 December up to the day push started, and the app's punch count matches the terminal's own count (taken with `tools/check_hikvision.py`) for the whole period from 1 December

### M2-8b Confirm push misses nothing
Labels: backend
Once the nightly backfill runs (M2-6), monitor push and backfill side by side for a week. January work.

**Acceptance criteria**
- One week with zero events found by backfill that push missed, or every gap explained
- Depends on M2-6 and M2-8a

## M3 · Shift detection and exceptions
Goal: the app turns punches into shifts and shows shift leaders what needs fixing.
Done when: shift leaders use the exceptions list daily for two weeks and open exceptions older than two days stay near zero.

### M3-1 Synthetic test fixtures
Labels: data, backend
Generator for synthetic punch sequences modelled on `docs/attendance-findings.md`: rotations, night shifts across midnight, doubles, duplicates, missing punches, 104 bursts, a rotation change on Monday. Expected shifts written alongside.

**Acceptance criteria**
- At least 20 named scenarios with expected output
- No real names or punches in fixtures

### M3-2 Detection core
Labels: backend
Pure-Python `detect_shifts` implementing dedupe, boundary candidates, DP pairing, 104 fallback, unpaired classification and flags. No ORM inside. Spec §5.

**Acceptance criteria**
- All synthetic scenarios pass
- Run on the historical import gives results the factory confirms for a sample week
- Deterministic: same input and settings version, same output

### M3-3 Persist shifts and recompute
Labels: backend
WorkedShift and ShiftException models; recompute affected employees and window when punches arrive, corrections are made or settings change. Corrected and manual shifts are never overwritten. Spec §3.4, §5.8.

**Acceptance criteria**
- Recompute never creates shifts or exceptions with a business date before `Company.counting_starts_on`; a test proves a December punch creates no WorkedShift or ShiftException (see D-2)
- A late-arriving backfill punch updates the affected shift and closes the exception it fixes
- Recompute is idempotent

### M3-4 Exceptions screen for shift leaders
Labels: frontend, backend
Mobile list of open exceptions for the leader's people, grouped by day, with the punches around each one and three actions: add the missing time, confirm as is, mark absence. Spec §6.

**Acceptance criteria**
- Each action takes at most two taps plus a reason
- Every action is audited and triggers recompute
- Works on a mid-range Android phone over mobile data

### M3-5 Manual punches and corrections
Labels: backend, frontend
ManualPunch with reason and approver; office can add, approve or reject; manual punches are always visible as manual in every view.

**Acceptance criteria**
- A manual punch never overwrites or hides a real punch
- Office override of a shift leader's resolution is audited

### M3-6 Today screen
Labels: frontend, backend
Who is in now (last punch per person), shifts in progress, open exceptions count. Owner and office landing page.

**Acceptance criteria**
- Updates within a minute of a punch
- Loads in under 2 seconds on mobile data

### M3-7 Daily exceptions summary and adoption metric
Labels: backend
09:00 in-app summary per shift leader; weekly exceptions per 100 shifts on the dashboard.

**Acceptance criteria**
- Metric visible per week since go-live
- Summary lists only that leader's people

## M4 · Timesheets and absences
Goal: correct hours per person per month, ready for the accountant.
Done when: the accountant receives a month of hours from the app and confirms it matches reality.

### M4-1 Timesheet calculation
Labels: backend
TimesheetDay recomputed from shifts, absences and holidays: worked, night (22:00-06:00), Sunday, holiday, overtime, late, early leave. Spec §7.

**Acceptance criteria**
- Unit tests for night and holiday overlaps across midnight and month boundaries
- Recalculates when any input changes
- Only days on or after `Company.counting_starts_on` are included; a test proves punches before it (the December dry run) never reach timesheets or pay

### M4-2 Absences and leave
Labels: backend, frontend
LeaveType and Absence; shift leaders request, office or owner approves; absence days show in the calendar and timesheet. Spec §3.5.

**Acceptance criteria**
- Paid absences count according to their type
- Approval and rejection are audited

### M4-3 Employee month view
Labels: frontend
Month calendar with shift codes per day, totals, corrections history, links to punches.

**Acceptance criteria**
- Readable on a phone; totals match the timesheet calculation

### M4-4 Company month grid and Excel export
Labels: frontend, backend
Employees x days grid with shift codes and totals; export to Excel for the accountant.

**Acceptance criteria**
- Export opens correctly in Excel and LibreOffice
- Totals in the export equal the on-screen totals

### M4-5 Month close
Labels: backend, frontend
Close a month only with no open exceptions; snapshot TimesheetDays for payroll; reopening requires owner approval and is audited.

**Acceptance criteria**
- Closed months cannot change silently; any change after close needs reopen

## M5 · Payroll
Goal: the app calculates pay that matches the accountant to the cent for two consecutive months.
Done when: two parallel months with zero unexplained differences, signed off by the accountant.

### M5-1 Collect pay rules and a reference month
Labels: needs-input
From the accountant: pay basis per employee, premiums and how they combine, overtime definition, contribution rates and limits, tax brackets, rounding, how advances are handled, and the full payroll of one recent month as a reference.

**Acceptance criteria**
- Every **(confirm)** item in spec §3.6 and §8 has an answer
- Reference month figures available (kept outside the repo)

### M5-2 Pay profiles, rule sets and advances
Labels: backend, frontend
PayProfile, PayRuleSet (versioned, effective dates) and Advance models with office screens. Spec §3.6.

**Acceptance criteria**
- No rate exists in code; all come from a rule set
- Changing a rule creates a new version from a date

### M5-3 Pay calculation engine
Labels: backend
Pure function from timesheet snapshot, profile, rule set and advances to explained payslip lines: base, premiums, gross, contributions with limits, tax by brackets, advances, net, employer contributions. Spec §8.

**Acceptance criteria**
- Unit tests built from the reference month reproduce the accountant's results
- Each line shows quantity x rate

### M5-4 Pay run workflow
Labels: backend, frontend
PayRun draft -> calculated -> reviewed -> approved -> locked; owner approves; locked runs immutable, later corrections as adjustments in the next run.

**Acceptance criteria**
- Only the owner can approve; every transition audited
- A locked run cannot change

### M5-5 Parallel run comparison
Labels: backend, frontend
Import the accountant's figures (CSV) for a month and show differences per employee and per line.

**Acceptance criteria**
- Differences are listed with the line that causes them
- Two months with zero unexplained differences before go-live

### M5-6 Payslips and payroll export
Labels: backend, frontend
Payslip PDF per employee (Albanian) and a payroll CSV/Excel for the accountant. The Alfa / Finance 5 import format comes later.

**Acceptance criteria**
- Accountant confirms the export is usable for their payroll filing

## M6 · Go-live
Goal: the factory runs on the app without Mario in the loop day to day.
Done when: one full month runs end to end (punches, exceptions, hours, pay) with the factory doing the daily work.

### M6-1 Security review
Labels: infra, backend
Check permissions per role, ingest endpoint, secrets, HTTPS, VPN restrictions, dependency audit, admin access logging.

**Acceptance criteria**
- Findings fixed or documented with a decision

### M6-2 Albanian user guides
Labels: data
One-page guides with screenshots: shift leaders (exceptions), office (corrections, month close, pay run), owner (dashboard, approvals). Worker notice about the terminal: just look at the camera.

**Acceptance criteria**
- Guides reviewed by one shift leader and the office person

### M6-3 Training and handover
Labels: needs-input
Short sessions with shift leaders and the office; agree who to call for what; Mario's support only for failures.

**Acceptance criteria**
- Each shift leader has resolved exceptions on their own phone
- Support contacts written down

### M6-4 Go-live month review
Labels: data
After the first month: exceptions trend, time spent by shift leaders and office, pay differences, issues raised. Decide what to improve before phase 2 (scrap intake).

**Acceptance criteria**
- Review written in `docs/` with decisions for the next phase
