# Technical spec: phases 0 and 1 (foundation and workforce)

Status: draft, 2026-12-18. Decisions come from `CLAUDE.md`; facts about the terminal and real data from `docs/terminal.md` and `docs/attendance-findings.md`. Anything marked **(confirm)** needs an answer from the factory or the accountant before it is built.

## 1. Goals

1. Every punch from the terminal reaches the app within a minute, and no punch is lost when the internet or the app is down.
2. Each working day, shift leaders see an exceptions list (missing punches, odd shifts) and fix it on their phone.
3. At month end the app produces correct hours per person, then correct pay, matched against the accountant's numbers before anyone relies on it.

Out of scope here: scrap intake, production, orders, deliveries, fiscal invoicing, the accounting import format.

## 2. Architecture

```
Terminal (DS-K1T671M) --HTTPS push--> Caddy --> Django API --> PostgreSQL
                                          |          |
                                          |          +--> Redis <-- Celery worker / beat
                                          +--> Next.js PWA (same domain)
Factory LAN <--VPN (WireGuard)-- Celery backfill job (nightly ISAPI pull)
```

- **One domain**, e.g. `app.<domain>`: Caddy serves the Next.js app at `/` and proxies `/api/` and `/admin/` to Django. Same origin means plain Django session cookies with CSRF, no tokens in the browser.
- **Services (Docker Compose):** `caddy` (TLS via Let's Encrypt), `api` (Django + Gunicorn), `worker` and `beat` (Celery), `web` (Next.js), `db` (PostgreSQL 16), `redis`.
- **Repo layout:**
  ```
  backend/     Django project (config/) and apps (see 3)
  frontend/    Next.js app (App Router, TypeScript), PWA
  infra/       docker-compose.yml, Caddyfile, backup scripts, env examples
  tools/       standalone scripts (check_hikvision.py)
  docs/
  ```
- **Time:** store all timestamps as UTC `timestamptz`; the company has a time zone (`Europe/Tirane`) used for every day boundary, shift template and report. Never compute in naive local time.

## 3. Django apps and data model

Every business model has `company` (FK), `created_at`, `updated_at`. Primary keys are UUIDs unless noted. Querysets are always filtered by the user's company through a shared manager, even though there is one company today.

### 3.1 `core`

- **Company**: name, nipt (tax id), timezone, locale (`sq`), settings JSON for small flags.
  - `counting_starts_on` (date, 1 January 2027): nothing before it is stored as a shift, exception, timesheet day or pay line. Punches before it (the December dry run) stay stored unchanged; only the dry-run report runs detection on them, in memory.
- **User**: Django custom user (email login), company, role (`owner`, `office`, `shift_leader`, `admin`), is_active, preferred language.
- **AuditLog**: actor (user or system), action (`create`/`update`/`delete`/`approve`/...), object type and id, before/after JSON, reason text, timestamp. Written by a service function, not signals, so every write has an explicit reason.

### 3.2 `people`

- **Employee**: company, external_no (the terminal's `employeeNoString`, unique per company), first_name, last_name, status (`active`, `inactive`, `left`), hire_date, leave_date, department (`production`, `day_group`, `office`, ... free list), is_shift_worker, pay fields live in payroll (3.6).
- Sync: names come from the terminal on first sight of an unknown `employeeNo` (created as `active`, flagged for review). The office completes the record. **(confirm)** the 7 enrolled people who never punch.

### 3.3 `attendance`

- **Device**: company, name, model, serial, lan_address, ingest_token (random, 32+ bytes, stored hashed), last_event_at, last_backfill_at, is_active.
- **RawEvent**: device, received_via (`push`/`backfill`/`manual_import`), payload JSON (exactly as received), received_at. Never edited.
- **Punch**: company, device, employee (nullable until matched), external_no, occurred_at, minor_code (75, 104, ...), kind (`scan_ok`, `recognised_no_record`, `failed`), terminal_status (raw attendance status, hint only), serial_no, raw_event FK, dedupe_key.
  - Unique constraint on (device, serial_no) when serial_no is present; otherwise on (device, external_no, occurred_at, minor_code).
  - Door events (21/22) and other non-person events are stored as RawEvent only.
- **ManualPunch**: employee, occurred_at, reason, created_by, approved_by. Used to fill a missing punch; feeds shift detection like a real one but is always shown as manual.

### 3.4 `shifts`

- **ShiftTemplate**: company, code (`M`, `A`, `N`, `D`), name (sq/en), start_time, end_time (local), crosses_midnight, paid_minutes, is_active, effective_from, effective_to.
  - Seed: M 06:00-14:00, A 14:00-22:00, N 22:00-06:00, D 07:00-15:30. **(confirm)** official times and paid breaks.
- **DetectionSettings** (versioned, effective dates): dedupe_window (3 min), start_tolerance_before/after, end_tolerance_before/after, min_shift (2 h), max_shift (17 h), allow_doubles (true), use_104_as_fallback (true).
- **WorkedShift**: company, employee, template (nullable for irregular), business_date (date the shift started, local), start_punch, end_punch (nullable), start_at, end_at, source (`detected`, `corrected`, `manual`), status (`ok`, `exception`, `resolved`), detection_version, flags (array: `missing_end`, `missing_start`, `double`, `irregular`, `inferred_from_104`, `late`, `early_leave`, `overtime`).
- **ShiftException**: worked_shift (nullable for orphan punches), employee, type (`missing_end`, `missing_start`, `orphan_punch`, `irregular_length`, `unknown_employee`, `overlap`), business_date, status (`open`, `resolved`, `ignored`), resolution (`manual_punch`, `confirmed_as_is`, `absence`, `merged`), resolved_by, resolved_at, note.

### 3.5 `timesheets` and `leave`

- **Holiday**: company, date, name, is_paid. Official Albanian public holidays seeded per year. **(confirm)** list with the accountant.
- **TimesheetDay** (materialised, recomputed): employee, business_date, worked_minutes, night_minutes (22:00-06:00), sunday_minutes, holiday_minutes, overtime_minutes, late_minutes, early_leave_minutes, shift_count, has_open_exceptions.
- **LeaveType**: code (`annual`, `sick`, `unpaid`, `other`), paid, counts_as_worked.
- **Absence**: employee, type, start_date, end_date, half_day, note, approved_by, status.

### 3.6 `payroll` (phase 1, step 6)

- **PayProfile** (versioned): employee, pay_basis (`monthly`, `hourly`), base_amount (ALL), contract_hours_per_month, effective_from.
- **PayRuleSet** (versioned, effective_from/to; all values from the accountant):
  - premiums: overtime %, night %, Sunday %, holiday %, and how they combine (additive or highest-only) **(confirm)**
  - overtime definition: daily (> 8 h) and/or weekly (> 40 h) and/or beyond template **(confirm)**
  - employee and employer social insurance and health insurance rates, minimum and maximum contribution base
  - income tax brackets (thresholds and rates) and any deductions
  - rounding rules
- **Advance**: employee, amount, date, note, recovered_in (pay run).
- **PayRun**: company, period (month), rule_set, status (`draft` -> `calculated` -> `reviewed` -> `approved` -> `locked`), calculated_at, approved_by. Locked runs are immutable; corrections go into the next run as adjustments.
- **Payslip**: pay_run, employee, inputs snapshot JSON (hours, rates, profile), lines (code, label, quantity, rate, amount), gross, employee_contributions, employer_contributions, tax, advances, net.
- **AccountantFigures**: pay_run, employee, gross, net, tax, contributions (imported from a CSV the accountant provides) for the parallel-run comparison.

## 4. Punch ingestion

### 4.1 Push (live)

- Endpoint: `POST /api/ingest/hikvision/<ingest_token>/`. The token is the only credential the terminal can carry, so it is long, random, per device, rotatable, and the endpoint is HTTPS only.
- Configure one HTTP Listening slot on the terminal: protocol HTTPS, host = app domain, port 443, URL = the path above.
- The terminal posts events as multipart or JSON depending on firmware. **Store the raw body in RawEvent first**, then parse; respond `200` quickly. Parsing failures never lose the event and show up on a device health page. Capture a real payload during M2 and add it (anonymised) as a test fixture before writing the parser.
- Rate: the factory produces a few hundred events a day; no queue needed for intake, but parsing runs in a Celery task so the response stays fast.

### 4.2 Backfill (gap filling)

- Nightly Celery task per device: ISAPI `AcsEvent` search for the last 48 hours (overlapping window), `major: 5, minor: 0`, pages of 30, Digest auth, through the factory VPN.
- Idempotent through the Punch unique constraints. Report counts (seen, new, duplicates) on the device health page and alert if the device was unreachable for more than 24 hours.
- Credentials for the terminal's ISAPI user live in environment secrets, never in the database. Create a dedicated read-only ISAPI user on the terminal if the firmware allows it.

### 4.3 Matching to employees

- Match on (company, external_no). Unknown numbers create a ShiftException `unknown_employee` and a draft Employee for the office to complete.

## 5. Shift detection

Deterministic function: `detect_shifts(employee, window_start, window_end, settings_version) -> [WorkedShift], [ShiftException]`. Pure Python, no ORM inside the core, so it is unit-testable with fixtures. It returns plain, unsaved objects and saves nothing; persisting them (and the `counting_starts_on` guard) is the caller's job, M3-3.

1. **Collect** punches for the window plus 24 h either side: kind `scan_ok` and ManualPunch; `recognised_no_record` (104) only if `use_104_as_fallback`.
2. **Deduplicate** `scan_ok` per employee within `dedupe_window`, keeping the first. Collapse 104 bursts to their first event and drop a burst if a `scan_ok` exists within 5 minutes.
3. **Candidates**: for each punch, the template boundaries (start or end of each active template, and of doubles M+A, A+N, N+M) within tolerance, computed in local time for the punch's date and the days either side.
4. **Pairing by dynamic programming** over the sorted punch list. For punch i, either leave it unpaired (score 0) or pair it with punch i+1:
   - pair matches a single template start and end: +10 minus a small penalty per minute of deviation
   - pair matches a double: +6
   - pair is 2-17 h but matches no template: +1, flag `irregular`
   - otherwise not pairable
   Take the maximum total. This resolves midnight crossings (06:00 out, 21:50 in) and boundary ambiguity (14:00) without a roster.
5. **104 fallback**: an unpaired 104 burst that completes a pair is used, flagged `inferred_from_104`, and the shift still raises an exception for confirmation.
6. **Unpaired punches** become `missing_end` or `missing_start` exceptions; the likely side comes from the boundary it sits on and the employee's nearest detected shifts (e.g. a lone 06:00 next to night shifts is a night end).
7. **Flags**: late (start after template start + grace), early_leave, overtime (end after template end + threshold), double.
8. **Recompute**: when punches arrive (push or backfill), when a correction is made, or when settings change, recompute affected employees for the window. Shifts with source `corrected`/`manual` are never overwritten; their exceptions stay resolved.

Golden tests: synthetic fixtures modelled on the findings (night rotation, doubles, missing check-outs, 104 bursts, duplicates, a rotation change on Monday). Never real punches.

## 6. Exceptions workflow

- Shift leaders see open exceptions for their shifts, newest first, grouped by day. Each card: name, what is missing, the punches around it, and three actions:
  1. **Add the missing time** (creates ManualPunch with reason, then recompute)
  2. **Confirm as is** (e.g. left early with permission)
  3. **Mark absence** (creates Absence)
- Office sees everything and can override. Every action writes AuditLog.
- Daily summary at 09:00 (in-app; push notification later): number of open exceptions per shift leader.
- Weekly metric: exceptions per 100 shifts, to track adoption.

## 7. Timesheets

- Recomputed from WorkedShift + Absence + Holiday whenever those change.
- Night minutes: overlap with 22:00-06:00 local. Sunday and holiday minutes: overlap with those local calendar days.
- Month view per employee and a company month grid (employees x days, shift code in each cell, totals at the end), exportable to Excel for the accountant until payroll is trusted.
- A month cannot be closed while it has open exceptions; closing snapshots the TimesheetDays used by the pay run.

## 8. Payroll

- Calculation is a pure function: `(timesheet snapshot, pay profile, rule set, advances) -> payslip lines`. Every line explains itself (quantity x rate).
- Sequence per employee: base pay for the period (pro-rated for joiners and leavers) -> premiums -> gross -> employee contributions (with base limits) -> taxable income -> income tax by brackets -> advances -> net. Employer contributions computed alongside.
- **No rates in code.** The first rule set is entered from the accountant's figures, with an effective date. **(confirm)** every value.
- Parallel run: import the accountant's figures for the same month, show differences per employee and per line; the target is zero differences for two consecutive months before go-live.
- Export for the accountant: CSV/Excel of payslips now; the Alfa / Finance 5 import format later.

## 9. Roles and permissions

| Action | owner | office | shift_leader | admin |
|---|---|---|---|---|
| See dashboard, all timesheets | yes | yes | own shifts | yes |
| Resolve exceptions | yes | yes | own shifts | yes |
| Edit employees | no | yes | no | yes |
| Leave approval | yes | yes | request only | yes |
| Pay profiles, rule sets | view | edit | no | edit |
| Calculate / review pay run | view | yes | no | yes |
| Approve / lock pay run | yes | no | no | no |
| Devices, settings, users | no | no | no | yes |

Shift leaders are linked to the employees they lead through a simple team assignment (team -> leader), since there is no roster. **(confirm)** how teams are organised.

## 10. API (DRF, `/api/v1/`)

- `auth/login`, `auth/logout`, `auth/me`
- `employees/` CRUD, `employees/{id}/timesheet?month=`
- `devices/`, `devices/{id}/health`
- `ingest/hikvision/{token}/` (POST, no session)
- `punches/?employee=&from=&to=`, `manual-punches/` (POST)
- `shifts/?employee=&from=&to=`, `shifts/recompute` (admin)
- `exceptions/?status=open&date=`, `exceptions/{id}/resolve` (POST with action)
- `absences/` CRUD, `holidays/`
- `timesheets/month?month=` (grid), `timesheets/month/export?month=`
- `pay-runs/`, `pay-runs/{id}/calculate`, `/review`, `/approve`, `/lock`, `/compare`, `/export`
- `settings/shift-templates`, `settings/detection`, `settings/pay-rules`
- `audit/?object_type=&object_id=` (one record's history)

OpenAPI schema generated with drf-spectacular; the frontend client is generated from it.

## 11. Screens (Next.js PWA, Albanian first)

1. **Login**
2. **Today**: who is in now (last punch per person), shifts in progress, open exceptions count
3. **Exceptions**: the shift leader's main screen (see 6)
4. **Employee**: profile, month calendar with shift codes, hours totals, history of corrections
5. **Month grid**: employees x days, totals, export
6. **Absences**: request, approve
7. **Pay run**: status, per-employee payslip, comparison with the accountant, approve
8. **Settings**: shift templates, detection tolerances, pay rules, holidays, users, devices

Mobile layout first (shift leaders and owner), table-heavy screens (month grid, pay run) also usable on desktop for the office. i18n with `next-intl`, `sq` default, `en` available.

## 12. Security and personal data

- No biometrics: the app never requests or stores face data.
- Employee data access limited by role; AuditLog on every change; admin actions logged.
- Personal data never in the repo, fixtures are synthetic; production data never copied to dev machines unanonymised.
- Backups: nightly `pg_dump`, encrypted, copied off the server, 30 daily + 12 monthly kept; a restore test every quarter.
- HTTPS everywhere; terminal web port never exposed to the internet; VPN only for backfill.
- Dependency updates via Dependabot.

## 13. Operations

- **CI (GitHub Actions):** backend lint (ruff), type check (mypy, lenient at first), tests (pytest with PostgreSQL service); frontend lint, type check, build.
- **Deploy:** on push to `main` after CI passes, build images, push to GHCR, SSH to the VPS, `docker compose pull && up -d`, run migrations. Manual approval step for production.
- **Monitoring:** Sentry (backend and frontend), uptime check on `/api/health`, device health alert when no events arrive during working hours.
- **Environments:** local (compose), production. A staging environment only if needed later.

## 14. Open questions

- Official shift times, paid breaks, lateness tolerance, overtime definition
- Pay rules and current figures from the accountant (one recent month to compare against)
- How shift leaders and teams are organised
- The 7 enrolled people who do not punch
- VPN option for backfill: does the factory router support WireGuard, or do we place a small box on site?
