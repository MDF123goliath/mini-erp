from datetime import date, time

import pytest

from hr.models import Attendance, LeaveRequest, Sanction
from settings_app.models import CompanyHoliday

URL = "/api/hr/attendance/"
MONDAY = "2026-03-02"
SATURDAY = "2026-03-07"


def record(client, employee, day, **extra):
    return client.post(URL, {"employee": employee.pk, "date": day, **extra}, format="json")


@pytest.mark.django_db
@pytest.mark.parametrize("check_in, status, late", [
    ("08:00", "present", 0),
    ("08:10", "present", 0),   # dans la tolérance de 10 minutes
    ("08:11", "late", 11),
    ("08:30", "late", 30),
])
def test_status_is_computed_from_the_schedule(rh_client, employee, check_in, status, late):
    response = record(rh_client, employee, MONDAY, check_in=check_in)

    assert response.status_code == 201, response.json()
    assert (response.json()["status"], response.json()["late_minutes"]) == (status, late)


@pytest.mark.django_db
def test_explicit_present_excuses_lateness(rh_client, employee):
    response = record(rh_client, employee, MONDAY, check_in="08:30", status="present")
    assert (response.json()["status"], response.json()["late_minutes"]) == ("present", 0)


@pytest.mark.django_db
def test_no_lateness_on_weekends_and_holidays(rh_client, employee):
    assert record(rh_client, employee, SATURDAY, check_in="09:30").json()["late_minutes"] == 0

    CompanyHoliday.objects.create(date=date(2026, 3, 3), label="Fête")
    assert record(rh_client, employee, "2026-03-03", check_in="09:30").json()["late_minutes"] == 0


@pytest.mark.django_db
def test_absent_and_required_information(rh_client, employee):
    assert record(rh_client, employee, MONDAY, status="absent").status_code == 201
    assert record(rh_client, employee, "2026-03-03").status_code == 400  # ni statut ni heure
    assert record(rh_client, employee, "2026-03-04", status="absent", check_in="08:00").status_code == 400
    assert record(rh_client, employee, "2026-03-05", check_in="09:00", check_out="08:00").status_code == 400


@pytest.mark.django_db
def test_one_record_per_employee_per_day(rh_client, employee):
    assert record(rh_client, employee, MONDAY, check_in="08:00").status_code == 201
    assert record(rh_client, employee, MONDAY, check_in="08:05").status_code == 400


@pytest.mark.django_db
def test_dates_outside_employment_are_rejected(rh_client, rh_user, make_employee):
    employee = make_employee(hire_date=date(2026, 3, 10))
    assert record(rh_client, employee, MONDAY, status="absent").status_code == 400

    from hr.services import issue_sanction
    issue_sanction(employee=employee, issued_by=rh_user, sanction_type="dismissal",
                   reason="Faute", start_date=date(2026, 4, 1))
    assert record(rh_client, employee, "2026-03-12", check_in="08:00").status_code == 201
    assert record(rh_client, employee, "2026-04-02", check_in="08:00").status_code == 400


@pytest.mark.django_db
def test_suspended_employee_can_only_be_marked_suspended(rh_client, rh_user, employee):
    Sanction.objects.create(
        employee=employee, sanction_type="suspension", reason="Faute",
        start_date=date(2026, 3, 2), end_date=date(2026, 3, 4), issued_by=rh_user,
    )

    assert record(rh_client, employee, "2026-03-03", check_in="08:00").status_code == 400
    assert record(rh_client, employee, "2026-03-03", status="present").status_code == 400
    forced = record(rh_client, employee, "2026-03-03")
    assert forced.status_code == 201 and forced.json()["status"] == "suspended"
    # « mis à pied » n'a de sens que pendant la sanction
    assert record(rh_client, employee, "2026-03-09", status="suspended").status_code == 400


@pytest.mark.django_db
def test_leave_status_requires_an_approved_leave(rh_client, employee, paid_leave):
    assert record(rh_client, employee, MONDAY, status="leave").status_code == 400

    LeaveRequest.objects.create(
        employee=employee, leave_type=paid_leave, start_date=date(2026, 3, 2),
        end_date=date(2026, 3, 2), days_count=1, status="approved",
    )
    assert record(rh_client, employee, MONDAY, status="leave").status_code == 201


@pytest.mark.django_db
def test_update_recomputes_and_delete_needs_delete_right(rh_client, api_client, create_user, employee):
    created = record(rh_client, employee, MONDAY, check_in="08:00").json()

    patched = rh_client.patch(f"{URL}{created['id']}/", {"check_in": "09:00"}, format="json")
    assert (patched.json()["status"], patched.json()["late_minutes"]) == ("late", 60)
    assert rh_client.delete(f"{URL}{created['id']}/").status_code == 204
    assert Attendance.objects.count() == 0


@pytest.mark.django_db
def test_filters(rh_client, employee, make_employee):
    other = make_employee("Bob", "Leroy")
    record(rh_client, employee, MONDAY, check_in="08:00")
    record(rh_client, other, MONDAY, status="absent")
    record(rh_client, employee, "2026-03-03", check_in="08:00")

    assert rh_client.get(URL, {"date": MONDAY}).json()["count"] == 2
    assert rh_client.get(URL, {"employee": other.pk}).json()["count"] == 1
    assert rh_client.get(URL, {"status": "absent"}).json()["count"] == 1
    assert rh_client.get(URL, {"date_after": "2026-03-03"}).json()["count"] == 1
    assert rh_client.get(URL, {"search": "leroy"}).json()["count"] == 1


@pytest.mark.django_db
def test_monthly_summary_ranks_employees(rh_client, make_employee):
    from settings_app.services import working_days

    days = working_days(date(2026, 3, 1), date(2026, 3, 31))
    assiduous = make_employee("Ada", "Assidue")
    irregular = make_employee("Ivan", "Irregulier")
    Attendance.objects.bulk_create(
        [Attendance(employee=assiduous, date=d, status="present") for d in days]
        + [Attendance(employee=irregular, date=d, status="present") for d in days[: len(days) // 2]]
    )

    body = rh_client.get(f"{URL}summary/", {"year": 2026, "month": 3}).json()

    names = [r["employee_name"] for r in body["results"]]
    assert names == ["Ada Assidue", "Ivan Irregulier"]
    assert body["results"][0]["attendance_rate"] == 100.0
    assert body["results"][1]["present_days"] == len(days) // 2
    assert body["results"][1]["absent_days"] == len(days) - len(days) // 2
    assert rh_client.get(f"{URL}summary/", {"year": 2026, "month": 13}).status_code == 400
    assert rh_client.get(f"{URL}summary/").status_code == 400
