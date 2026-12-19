"""Load employees from a CSV file: the first list, or a corrected one later.

    uv run python manage.py import_employees punonjesit.csv --dry-run
    uv run python manage.py import_employees punonjesit.csv

Columns (header row; case, spaces and underscores ignored):

    external_no      terminal number; also read as employeeNo, employeeNoString, nr
    first_name, last_name, or one `name` column split at the first space
    status           active / inactive / left (also aktiv, joaktiv, larguar)
    hire_date, leave_date   2024-03-01, 01.03.2024 or 01/03/2024
    department
    is_shift_worker  po/jo, yes/no, true/false, 1/0

A row whose number exists already updates that employee: only the cells that
are filled in and different change, and each change is audited. A blank cell
never clears a value: to clear one, or to bring someone who left back to work,
edit the employee in the app. Nothing is
saved if any row has a problem. Run it when nobody is editing people: a person changed in the
app while the import runs is overwritten by the file's cells, and the audit log shows both.
The file holds personal data: keep it out of
the repository.
"""

import csv
import datetime
from contextlib import suppress
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import audit
from core.models import Company

from ...models import Employee, EmployeeStatus

ACTOR = "CSV import"

COLUMN_ALIASES = {
    "externalno": "external_no",
    "employeeno": "external_no",
    "employeenostring": "external_no",
    "nr": "external_no",
    "firstname": "first_name",
    "lastname": "last_name",
    "name": "name",
    "status": "status",
    "hiredate": "hire_date",
    "leavedate": "leave_date",
    "department": "department",
    "isshiftworker": "is_shift_worker",
}
STATUS_ALIASES = {
    **{value: value for value in EmployeeStatus.values},
    "aktiv": EmployeeStatus.ACTIVE,
    "joaktiv": EmployeeStatus.INACTIVE,
    "larguar": EmployeeStatus.LEFT,
}
TRUE, FALSE = {"po", "yes", "true", "1", "x"}, {"jo", "no", "false", "0"}
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y")


class RowError(ValueError):
    pass


def _column(header: str) -> str | None:
    return COLUMN_ALIASES.get(header.strip().lower().replace("_", "").replace(" ", ""))


def _date(value: str) -> datetime.date:
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise RowError(f"date {value!r} is not like 2024-03-01 or 01.03.2024")


def _values(row: dict[str, str]) -> dict:
    """The filled-in cells of one row as model values. Blank cells are left out."""
    cells = {key: (value or "").strip() for key, value in row.items() if key}
    values: dict = {}
    if name := cells.pop("name", ""):
        first, _, last = name.partition(" ")
        values["first_name"] = first
        if last.strip():  # a one-word name must not clear the last name already there
            values["last_name"] = last.strip()
    for key, cell in cells.items():
        if not cell:
            continue
        if key == "status":
            if cell.lower() not in STATUS_ALIASES:
                raise RowError(f"status {cell!r} is not one of {', '.join(EmployeeStatus.values)}")
            values[key] = STATUS_ALIASES[cell.lower()]
        elif key in ("hire_date", "leave_date"):
            values[key] = _date(cell)
        elif key == "is_shift_worker":
            if cell.lower() not in TRUE | FALSE:
                raise RowError(f"is_shift_worker {cell!r} is not po/jo")
            values[key] = cell.lower() in TRUE
        else:
            values[key] = cell
    return values


class Command(BaseCommand):
    help = "Create or update employees from a CSV file (see the module docstring for columns)."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument(
            "--company", help="Company id or exact name; needed if there are several."
        )
        parser.add_argument(
            "--reason", help='Kept in the audit log. Default: "Imported from <file>".'
        )
        parser.add_argument("--dry-run", action="store_true", help="Check and count; save nothing.")

    def handle(self, *args, path, company=None, reason=None, dry_run=False, **options):
        target = self._company(company)
        reason = reason or f"Imported from {Path(path).name}"
        rows = self._read(path)

        existing = {e.external_no: e for e in Employee.objects.for_company(target)}
        seen: dict[str, int] = {}
        planned, errors = [], []
        for line, row in rows:
            try:
                values = _values(row)
                number = values.get("external_no", "")
                if not number:
                    raise RowError("no terminal number")
                if number in seen:
                    raise RowError(f"number {number} is also on line {seen[number]}")
                seen[number] = line
                employee = existing.get(number) or Employee(company=target)
                before = None if employee._state.adding else audit.snapshot(employee)
                for field, value in values.items():
                    setattr(employee, field, value)
                employee.full_clean()
                planned.append((employee, before, list(values)))
            except RowError as exc:
                errors.append(f"line {line}: {exc}")
            except ValidationError as exc:
                problems = "; ".join(f"{k}: {' '.join(v)}" for k, v in exc.message_dict.items())
                errors.append(f"line {line}: {problems}")
        if errors:
            raise CommandError("Nothing was saved. Fix these lines:\n" + "\n".join(errors))

        counts = {"created": 0, "updated": 0, "unchanged": 0}
        with transaction.atomic():
            for employee, before, fields in planned:
                if before is None:
                    employee.save()
                    audit.record(
                        ACTOR, "create", employee, after=audit.snapshot(employee), reason=reason
                    )
                    counts["created"] += 1
                elif (after := audit.snapshot(employee)) != before:
                    # Only what the file set: an edit made in the app meanwhile survives.
                    employee.save(update_fields=[*fields, "updated_at"])
                    audit.record(ACTOR, "update", employee, before, after, reason=reason)
                    counts["updated"] += 1
                else:
                    counts["unchanged"] += 1
            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(
            f"{target}: Created {counts['created']}, updated {counts['updated']}, "
            f"unchanged {counts['unchanged']}."
        )
        if dry_run:
            self.stdout.write("Dry run: nothing was saved.")

    def _company(self, wanted: str | None) -> Company:
        if wanted:
            match = Company.objects.filter(name=wanted)
            with suppress(ValidationError):  # not a UUID: by name only
                match = match | Company.objects.filter(pk=wanted)
            if match.count() != 1:
                raise CommandError(f"No single company is {wanted!r}.")
            return match.get()
        companies = list(Company.objects.all()[:2])
        if len(companies) != 1:
            raise CommandError("There is not exactly one company: say which with --company.")
        return companies[0]

    def _read(self, path: str) -> list[tuple[int, dict[str, str]]]:
        try:
            # utf-8-sig drops the byte-order mark Excel writes; newline="" lets the
            # csv module handle line breaks inside quoted cells.
            with Path(path).open(encoding="utf-8-sig", newline="") as file:
                try:
                    dialect = csv.Sniffer().sniff(file.readline(), delimiters=",;\t")
                except csv.Error:
                    dialect = csv.excel
                file.seek(0)
                reader = csv.reader(file, dialect)
                header = next(reader, [])
                columns = [_column(h) for h in header]
                if "external_no" not in columns:
                    raise CommandError(
                        "The file needs an external_no column (the terminal number)."
                    )
                if "name" not in columns and "first_name" not in columns:
                    raise CommandError("The file needs a name column, or first_name and last_name.")
                # line_num is the file line the row ends on, as a spreadsheet shows it.
                return [
                    (
                        reader.line_num,
                        {c: cell for c, cell in zip(columns, cells, strict=False) if c},
                    )
                    for cells in reader
                    if any(cell.strip() for cell in cells)
                ]
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            raise CommandError(f"Cannot read {path}: {exc}") from exc
