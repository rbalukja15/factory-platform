"""Employee records: one per person, unique terminal number, every change audited (M1-4)."""

import datetime

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import AuditLog, Role
from people.models import Employee, EmployeeStatus

pytestmark = pytest.mark.django_db

LIST = "/api/v1/employees/"


def detail(employee) -> str:
    return f"{LIST}{employee.pk}/"


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def office(make_user):
    return client_for(make_user(Role.OFFICE))


@pytest.fixture
def make_employee(company_a):
    def make(external_no="101", first_name="Arben", last_name="Hoxha", **extra):
        extra.setdefault("company", company_a)
        return Employee.objects.create(
            external_no=external_no, first_name=first_name, last_name=last_name, **extra
        )

    return make


def history(employee):
    return list(
        AuditLog.objects.filter(object_id=str(employee.pk))
        .order_by("created_at")
        .values("action", "before", "after", "reason", "actor_label")
    )


class TestModel:
    def test_terminal_number_is_unique_per_company(self, make_employee, company_b):
        make_employee("7")
        make_employee("7", company=company_b)  # another factory may reuse it
        with pytest.raises(IntegrityError), transaction.atomic():
            make_employee("7", first_name="Other")

    def test_leave_date_cannot_be_before_hire_date(self, make_employee):
        with pytest.raises(IntegrityError), transaction.atomic():
            make_employee(hire_date=datetime.date(2026, 5, 1), leave_date=datetime.date(2026, 4, 1))

    def test_someone_who_left_needs_a_leave_date(self, company_a):
        employee = Employee(
            company=company_a, external_no="1", first_name="A", status=EmployeeStatus.LEFT
        )
        with pytest.raises(ValidationError) as excinfo:
            employee.full_clean()
        assert set(excinfo.value.message_dict) == {"leave_date"}

    def test_only_someone_who_left_has_a_leave_date(self, company_a):
        for status in (EmployeeStatus.ACTIVE, EmployeeStatus.INACTIVE):
            employee = Employee(
                company=company_a,
                external_no="1",
                first_name="A",
                status=status,
                leave_date=datetime.date(2026, 1, 1),
            )
            with pytest.raises(ValidationError) as excinfo:
                employee.full_clean()
            assert set(excinfo.value.message_dict) == {"leave_date"}, status

    def test_str_names_the_person_and_number(self, make_employee):
        assert str(make_employee("12", "Ana", "")) == "Ana (12)"


class TestList:
    def test_lists_own_company_sorted_by_name(self, office, make_employee, company_b):
        make_employee("2", "Zana", "Bajrami")
        make_employee("1", "Ilir", "Aliu")
        make_employee("3", "Other", "Factory", company=company_b)

        body = office.get(LIST).json()

        assert body["count"] == 2
        assert [e["external_no"] for e in body["results"]] == ["1", "2"]
        assert body["results"][0] == {
            "id": body["results"][0]["id"],
            "external_no": "1",
            "first_name": "Ilir",
            "last_name": "Aliu",
            "full_name": "Ilir Aliu",
            "status": "active",
            "hire_date": None,
            "leave_date": None,
            "department": "",
            "is_shift_worker": True,
            "needs_review": False,
            "created_at": body["results"][0]["created_at"],
            "updated_at": body["results"][0]["updated_at"],
        }

    def test_search_by_name_or_number(self, office, make_employee):
        make_employee("101", "Arben", "Hoxha")
        make_employee("202", "Besa", "Krasniqi")
        make_employee("303", "Arta", "Leka")

        def found(query):
            return sorted(e["external_no"] for e in office.get(LIST, query).json()["results"])

        assert found({"search": "krasn"}) == ["202"]
        assert found({"search": "ar"}) == ["101", "303"]
        assert found({"search": "202"}) == ["202"]
        # Full name, as people type it.
        assert found({"search": "besa kras"}) == ["202"]

    def test_filter_by_status_and_department(self, office, make_employee):
        make_employee("1", department="Prodhim")
        make_employee("2", department="Zyra", status=EmployeeStatus.INACTIVE)
        make_employee("3", department="Prodhim", status=EmployeeStatus.INACTIVE)

        def found(query):
            return sorted(e["external_no"] for e in office.get(LIST, query).json()["results"])

        assert found({"status": "inactive"}) == ["2", "3"]
        assert found({"status": "inactive", "department": "Prodhim"}) == ["3"]
        assert office.get(LIST, {"status": "nope"}).status_code == 400

    def test_is_paged(self, office, company_a):
        Employee.objects.bulk_create(
            Employee(company=company_a, external_no=str(n), first_name=f"E{n:03}")
            for n in range(60)
        )
        first = office.get(LIST).json()
        assert (first["count"], len(first["results"])) == (60, 50)
        assert len(office.get(first["next"]).json()["results"]) == 10

    def test_departments_in_use(self, office, make_employee, company_b):
        make_employee("1", department="Prodhim")
        make_employee("2", department="Zyra")
        make_employee("3", department="Prodhim")
        make_employee("4")
        make_employee("5", department="Secret", company=company_b)
        assert office.get(f"{LIST}departments/").json() == ["Prodhim", "Zyra"]


class TestCreate:
    def test_office_adds_an_employee_and_it_is_audited(self, make_user, company_a):
        user = make_user(Role.OFFICE)
        response = client_for(user).post(
            LIST,
            {
                "external_no": " 55 ",
                "first_name": "Dritan",
                "last_name": "Shehu",
                "hire_date": "2026-03-02",
                "department": "Prodhim",
            },
            format="json",
        )

        assert response.status_code == 201, response.json()
        employee = Employee.objects.get()
        assert (employee.company, employee.external_no) == (company_a, "55")
        assert employee.status == EmployeeStatus.ACTIVE
        [entry] = history(employee)
        assert entry["action"] == "create"
        assert entry["before"] is None
        assert entry["after"]["external_no"] == "55"
        assert entry["actor_label"] == user.email
        assert entry["reason"]  # a fixed reason when none is given

    def test_a_given_reason_is_kept(self, office):
        office.post(
            LIST,
            {"external_no": "1", "first_name": "A", "reason": "Started today"},
            format="json",
        )
        assert history(Employee.objects.get())[0]["reason"] == "Started today"

    def test_terminal_number_must_be_free(self, office, make_employee, company_b):
        make_employee("9")
        make_employee("10", company=company_b)

        taken = office.post(LIST, {"external_no": "9", "first_name": "B"}, format="json")
        assert taken.status_code == 400
        assert set(taken.json()) == {"external_no"}
        # Another company's number is not this company's business.
        free = office.post(LIST, {"external_no": "10", "first_name": "B"}, format="json")
        assert free.status_code == 201

    def test_dates_and_status_are_checked(self, office):
        response = office.post(
            LIST,
            {"external_no": "1", "first_name": "A", "status": "left"},
            format="json",
        )
        assert response.status_code == 400
        assert set(response.json()) == {"leave_date"}
        response = office.post(
            LIST,
            {
                "external_no": "1",
                "first_name": "A",
                "hire_date": "2026-05-01",
                "leave_date": "2026-04-01",
            },
            format="json",
        )
        assert response.status_code == 400
        assert set(response.json()) == {"leave_date"}
        assert not AuditLog.objects.exists()

    def test_review_flag_and_company_are_not_writable(self, office, company_a, company_b):
        office.post(
            LIST,
            {
                "external_no": "1",
                "first_name": "A",
                "needs_review": True,
                "company": str(company_b.pk),
            },
            format="json",
        )
        employee = Employee.objects.get()
        assert (employee.company, employee.needs_review) == (company_a, False)


class TestUpdate:
    def test_edit_needs_a_reason_and_records_only_what_changed(self, make_user, make_employee):
        user = make_user(Role.OFFICE)
        employee = make_employee(department="Prodhim")
        client = client_for(user)

        no_reason = client.patch(detail(employee), {"department": "Zyra"}, format="json")
        assert no_reason.status_code == 400
        assert set(no_reason.json()) == {"reason"}

        response = client.patch(
            detail(employee), {"department": "Zyra", "reason": "Moved to the office"}, format="json"
        )

        assert response.status_code == 200
        assert response.json()["department"] == "Zyra"
        [entry] = history(employee)
        assert entry == {
            "action": "update",
            "before": {"department": "Prodhim"},
            "after": {"department": "Zyra"},
            "reason": "Moved to the office",
            "actor_label": user.email,
        }

    def test_deactivate(self, office, make_employee):
        employee = make_employee()
        response = office.patch(
            detail(employee),
            {"status": "left", "leave_date": "2026-12-01", "reason": "Resigned"},
            format="json",
        )
        assert response.status_code == 200
        employee.refresh_from_db()
        assert (employee.status, employee.leave_date) == ("left", datetime.date(2026, 12, 1))
        assert history(employee)[0]["after"] == {"status": "left", "leave_date": "2026-12-01"}

    def test_status_rules_apply_to_the_record_as_it_will_be(self, office, make_employee):
        employee = make_employee(hire_date=datetime.date(2026, 5, 1))
        response = office.patch(
            detail(employee), {"leave_date": "2026-04-01", "reason": "r"}, format="json"
        )
        assert response.status_code == 400
        assert set(response.json()) == {"leave_date"}

    def test_back_to_active_needs_the_leave_date_cleared(self, office, make_employee):
        employee = make_employee(status=EmployeeStatus.LEFT, leave_date=datetime.date(2026, 1, 1))
        kept = office.patch(detail(employee), {"status": "active", "reason": "r"}, format="json")
        assert kept.status_code == 400
        assert set(kept.json()) == {"leave_date"}
        cleared = office.patch(
            detail(employee),
            {"status": "active", "leave_date": None, "reason": "Rehired"},
            format="json",
        )
        assert cleared.status_code == 200

    def test_the_rules_are_checked_against_the_locked_row(self, office, make_employee, monkeypatch):
        # Another edit lands between this request reading the record and saving it:
        # the rules must see that edit, not the record as it was first read.
        from people import views

        employee = make_employee()
        real = views.EmployeeViewSet.get_object

        def get_object_after_a_concurrent_edit(viewset):
            stale = real(viewset)
            Employee.objects.filter(pk=employee.pk).update(
                status=EmployeeStatus.LEFT, leave_date=datetime.date(2026, 12, 1)
            )
            return stale

        monkeypatch.setattr(views.EmployeeViewSet, "get_object", get_object_after_a_concurrent_edit)
        response = office.patch(
            detail(employee), {"leave_date": None, "reason": "r"}, format="json"
        )
        assert response.status_code == 400
        employee.refresh_from_db()
        assert employee.leave_date == datetime.date(2026, 12, 1)

    def test_saving_without_a_change_writes_no_entry(self, office, make_employee):
        employee = make_employee()
        response = office.patch(
            detail(employee), {"first_name": employee.first_name, "reason": "r"}, format="json"
        )
        assert response.status_code == 200
        assert history(employee) == []

    def test_cannot_take_a_number_in_use(self, office, make_employee):
        make_employee("1")
        second = make_employee("2")
        response = office.patch(detail(second), {"external_no": "1", "reason": "r"}, format="json")
        assert response.status_code == 400
        assert set(response.json()) == {"external_no"}

    def test_keeping_its_own_number_is_fine(self, office, make_employee):
        employee = make_employee("1")
        response = office.patch(
            detail(employee), {"external_no": "1", "first_name": "X", "reason": "r"}, format="json"
        )
        assert response.status_code == 200

    def test_employees_are_never_deleted(self, office, make_employee):
        employee = make_employee()
        assert office.delete(detail(employee)).status_code == 405
        assert office.put(detail(employee), {}, format="json").status_code == 405
        assert Employee.objects.filter(pk=employee.pk).exists()

    def test_other_companys_employee_is_not_found(self, office, make_employee, company_b):
        theirs = make_employee(company=company_b)
        assert office.get(detail(theirs)).status_code == 404
        assert office.patch(detail(theirs), {"reason": "r"}, format="json").status_code == 404


@pytest.mark.parametrize(
    ("role", "may_write"),
    [(Role.OFFICE, True), (Role.ADMIN, True), (Role.OWNER, False), (Role.SHIFT_LEADER, False)],
)
def test_only_office_and_admin_change_employees(make_user, make_employee, role, may_write):
    client = client_for(make_user(role))
    employee = make_employee()
    assert client.get(detail(employee)).status_code == 200
    created = client.post(LIST, {"external_no": "2", "first_name": "B"}, format="json")
    changed = client.patch(detail(employee), {"first_name": "C", "reason": "r"}, format="json")
    assert (created.status_code, changed.status_code) == ((201, 200) if may_write else (403, 403))


class TestHistory:
    def test_only_office_and_admin_read_the_history(self, make_user, make_employee):
        employee = make_employee()
        client_for(make_user(Role.OFFICE)).patch(
            detail(employee), {"first_name": "Ardit", "reason": "Typo"}, format="json"
        )
        url = f"{reverse('audit-log')}?object_type=people.employee&object_id={employee.pk}"
        for role in Role:
            response = client_for(make_user(role, email=f"h-{role}@example.com")).get(url)
            if role in (Role.OFFICE, Role.ADMIN):
                assert response.status_code == 200, role
                assert [e["reason"] for e in response.json()["results"]] == ["Typo"]
            else:
                assert response.status_code == 403, role


def test_a_number_taken_in_a_race_is_a_400_not_a_500(office, make_employee, monkeypatch):
    # Both requests passed validation; the database lets only one through.
    from people.serializers import EmployeeSerializer

    make_employee("1")
    monkeypatch.setattr(EmployeeSerializer, "validate", lambda self, attrs: attrs)
    response = office.post(LIST, {"external_no": "1", "first_name": "B"}, format="json")
    assert response.status_code == 400
    assert set(response.json()) == {"external_no"}
    assert not AuditLog.objects.exists()


def test_admin_edits_need_a_reason_and_are_audited(admin_client, make_employee):
    employee = make_employee()
    url = reverse("admin:people_employee_change", args=[employee.pk])
    form = {
        "company": str(employee.company_id),
        "external_no": "101",
        "first_name": "Arben",
        "last_name": "Hoxha",
        "status": "active",
        "department": "",
        "is_shift_worker": "on",
    }
    assert admin_client.post(url, form).status_code == 200  # back with "reason required"
    assert admin_client.post(url, {**form, "last_name": "Hoxhaj", "audit_reason": "Typo"})[
        "Location"
    ]
    assert history(employee) == [
        {
            "action": "update",
            "before": {"last_name": "Hoxha"},
            "after": {"last_name": "Hoxhaj"},
            "reason": "Typo",
            "actor_label": "admin@example.com",
        }
    ]
    assert (
        admin_client.get(reverse("admin:people_employee_delete", args=[employee.pk])).status_code
        == 403
    )
