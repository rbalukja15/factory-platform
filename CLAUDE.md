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
