# Erasing personal data from the audit log

The audit log (`core.AuditLog`) is append-only: the model, its queryset and a
PostgreSQL trigger (`core/migrations/0004_auditlog.py`) refuse every UPDATE and
DELETE. Its `before` and `after` snapshots hold personal data: names and emails
of users, names, numbers and dates of employees.

## When erasure applies

Most requests will not need it. Employment, payroll and social insurance records
must be kept for years by law, and the audit log is part of how those records
can be trusted. Check with the accountant what must be kept and for how long
before erasing anything. What can be erased is data with no legal reason to stay:
for example someone entered by mistake, or a person whose retention period has
ended.

## Procedure

Redact, never delete: the entries stay, so the history still shows that a change
happened, when and by whom. Only the personal values are replaced.

1. Someone asks in writing. Record who asked, for whom, and why the data may go.
2. Write a one-off management command (or data migration) for that request and
   open a pull request for it. It is reviewed like any change. It must:
   - run in one transaction;
   - lift the trigger for that transaction only
     (`ALTER TABLE core_auditlog DISABLE TRIGGER core_auditlog_immutable`, then
     `ENABLE` before commit; the trigger name is in migration 0004);
   - replace the personal fields (names, email, external number, dates) in
     `before`, `after` and `object_repr` of the person's entries with
     `"[redacted]"`, leaving ids, actions, times, actors and reasons alone;
   - write one new audit entry, action `update`, on the person's record, with the
     reason "Personal data redacted on request <reference>" and no personal values;
   - redact the record itself the same way (an employee becomes `left` with a
     redacted name; it is not deleted, because punches and payslips point at it).
3. Take a database backup just before running it, run it once in production,
   and keep the pull request as the record of the erasure.
4. Old backups still hold the data until they expire. Say so in the answer to
   the person who asked.

The command is not written in advance on purpose: it should be rare, and code
that can lift the trigger should not sit in the repository waiting to be called.
