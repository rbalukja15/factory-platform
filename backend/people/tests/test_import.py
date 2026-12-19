"""First load of employees from a CSV (M1-4). The file itself is never committed."""

import datetime
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from core.models import AuditLog, Company
from people.models import Employee

pytestmark = pytest.mark.django_db


@pytest.fixture
def csv_file(tmp_path):
    def write(text: str, name="punonjesit.csv", encoding="utf-8"):
        path = tmp_path / name
        path.write_text(text, encoding=encoding)
        return str(path)

    return write


def run(path, *args) -> str:
    out = StringIO()
    call_command("import_employees", path, *args, stdout=out)
    return out.getvalue()


def test_imports_new_employees_and_audits_each(csv_file, company_a):
    path = csv_file(
        "external_no,first_name,last_name,department,hire_date,is_shift_worker\n"
        "1,Arben,Hoxha,Prodhim,2024-03-01,po\n"
        "2,Besa,Krasniqi,Zyra,15.01.2025,jo\n"
    )

    output = run(path)

    assert "Created 2, updated 0, unchanged 0" in output
    arben, besa = Employee.objects.order_by("external_no")
    assert (arben.company, arben.first_name, arben.last_name) == (company_a, "Arben", "Hoxha")
    assert (arben.hire_date, arben.is_shift_worker) == (datetime.date(2024, 3, 1), True)
    assert (besa.hire_date, besa.is_shift_worker) == (datetime.date(2025, 1, 15), False)
    entries = AuditLog.objects.filter(action="create")
    assert entries.count() == 2
    assert {(e.actor, e.actor_label, e.reason) for e in entries} == {
        (None, "CSV import", "Imported from punonjesit.csv")
    }


def test_reads_the_terminals_columns_and_excel_files(csv_file, company_a):
    # What tools/check_hikvision.py and the terminal export have: number and one name.
    # Excel in Albanian saves with ";" and a byte-order mark.
    path = csv_file(
        "employeeNoString;Name\n7;Dritan Shehu\n8;Ana\n9;Ermal Gjon Marku\n",
        encoding="utf-8-sig",
    )
    run(path)
    names = {e.external_no: (e.first_name, e.last_name) for e in Employee.objects.all()}
    assert names == {"7": ("Dritan", "Shehu"), "8": ("Ana", ""), "9": ("Ermal", "Gjon Marku")}


def test_running_again_updates_only_what_changed(csv_file, company_a):
    run(csv_file("external_no,first_name,last_name,department\n1,Arben,Hoxha,Prodhim\n2,Besa,K,\n"))
    path = csv_file(
        "external_no,first_name,last_name,department\n1,Arben,Hoxha,Zyra\n2,Besa,K,\n3,Ilir,Aliu,\n",
        name="again.csv",
    )

    output = run(path, "--reason", "Corrected list from the office")

    assert "Created 1, updated 1, unchanged 1" in output
    update = AuditLog.objects.get(action="update")
    assert (update.before, update.after) == ({"department": "Prodhim"}, {"department": "Zyra"})
    assert update.reason == "Corrected list from the office"


def test_a_blank_cell_does_not_clear_a_value(csv_file, company_a):
    run(csv_file("external_no,first_name,department\n1,Arben,Prodhim\n"))
    run(csv_file("external_no,first_name,department\n1,Arben,\n", name="b.csv"))
    assert Employee.objects.get().department == "Prodhim"


def test_any_bad_row_saves_nothing_and_names_every_problem(csv_file, company_a):
    path = csv_file(
        "external_no,first_name,status,hire_date\n"
        "1,Arben,active,2024-01-01\n"
        ",NoNumber,active,\n"
        "3,,active,\n"
        "4,Besa,retired,\n"
        "5,Ilir,active,31/31/2024\n"
        "1,Twice,active,\n"
        "6,Gone,left,\n"
    )

    with pytest.raises(CommandError) as excinfo:
        run(path)

    message = str(excinfo.value)
    for line in ("line 3:", "line 4:", "line 5:", "line 6:", "line 7:", "line 8:"):
        assert line in message, line
    assert "line 2:" not in message
    assert not Employee.objects.exists()
    assert not AuditLog.objects.exists()


def test_dry_run_saves_nothing(csv_file, company_a):
    output = run(csv_file("external_no,first_name\n1,Arben\n"), "--dry-run")
    assert "Created 1" in output
    assert "Dry run" in output
    assert not Employee.objects.exists()
    assert not AuditLog.objects.exists()


def test_needs_a_number_and_a_name_column(csv_file, company_a):
    with pytest.raises(CommandError, match="external_no"):
        run(csv_file("first_name\nArben\n"))
    with pytest.raises(CommandError, match="name"):
        run(csv_file("external_no,department\n1,Prodhim\n"))


def test_company_must_be_named_when_there_are_several(csv_file, company_a, company_b):
    path = csv_file("external_no,first_name\n1,Arben\n")
    with pytest.raises(CommandError, match="--company"):
        run(path)
    run(path, "--company", str(company_b.pk))
    assert Employee.objects.get().company == company_b
    run(path, "--company", "Fabrika A")
    assert Employee.objects.filter(company=company_a).exists()


def test_other_companies_are_not_touched(csv_file, company_a, company_b):
    Employee.objects.create(company=company_b, external_no="1", first_name="Theirs")
    run(csv_file("external_no,first_name\n1,Ours\n"), "--company", str(company_a.pk))
    assert Employee.objects.get(company=company_b).first_name == "Theirs"
    assert Employee.objects.get(company=company_a).first_name == "Ours"
    assert Company.objects.count() == 2


def test_a_line_break_inside_a_quoted_cell_stays_in_the_cell(csv_file, company_a):
    run(csv_file('external_no,first_name,department\n1,Arben,"Prodhim\x0bTurni A"\n2,Besa,Zyra\n'))
    assert dict(Employee.objects.values_list("external_no", "department")) == {
        "1": "Prodhim\x0bTurni A",
        "2": "Zyra",
    }


def test_a_one_word_name_keeps_the_last_name(csv_file, company_a):
    Employee.objects.create(
        company=company_a, external_no="1", first_name="Arben", last_name="Hoxha"
    )
    output = run(csv_file("employeeNoString,name\n1,Arben\n"))
    assert "unchanged 1" in output
    assert Employee.objects.get().last_name == "Hoxha"


def test_an_edit_made_during_the_import_is_not_overwritten(csv_file, company_a, monkeypatch):
    employee = Employee.objects.create(
        company=company_a, external_no="1", first_name="Arben", department="Prodhim"
    )
    real_full_clean = Employee.full_clean

    def full_clean_then_an_office_edit(self, *args, **kwargs):
        real_full_clean(self, *args, **kwargs)
        # The office changes the department after the import has read the row.
        Employee.objects.filter(pk=employee.pk).update(department="Zyra")

    monkeypatch.setattr(Employee, "full_clean", full_clean_then_an_office_edit)

    run(csv_file("external_no,first_name\n1,Arbeni\n"))

    employee.refresh_from_db()
    assert (employee.first_name, employee.department) == ("Arbeni", "Zyra")
