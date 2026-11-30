from datetime import date

import pytest

from hr.models import Attendance, LeaveBalance, LeaveRequest, Sanction
from hr.tests.conftest import future_monday
from settings_app.models import CompanyHoliday

URL = "/api/hr/leave-requests/"


def request_leave(client, employee, leave_type, start, end, **extra):
    return client.post(
        URL,
        {"employee": employee.pk, "leave_type": leave_type.pk, "start_date": str(start), "end_date": str(end), **extra},
        format="json",
    )


@pytest.mark.django_db
def test_days_count_uses_working_days_only(rh_client, employee, paid_leave):
    # lundi 2 -> dimanche 8 mars : le week-end ne compte pas
    response = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-08")

    assert response.status_code == 201, response.json()
    assert (response.json()["days_count"], response.json()["status"]) == (5, "pending")


@pytest.mark.django_db
def test_company_holidays_are_not_counted(rh_client, employee, paid_leave):
    CompanyHoliday.objects.create(date=date(2026, 3, 4), label="Fête")
    response = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-06")
    assert response.json()["days_count"] == 4


@pytest.mark.django_db
def test_request_validation(rh_client, employee, paid_leave):
    assert request_leave(rh_client, employee, paid_leave, "2026-03-07", "2026-03-08").status_code == 400  # week-end
    assert request_leave(rh_client, employee, paid_leave, "2026-03-06", "2026-03-02").status_code == 400
    assert request_leave(rh_client, employee, paid_leave, "2026-12-28", "2027-01-02").status_code == 400  # deux années
    assert request_leave(rh_client, employee, paid_leave, "2024-12-02", "2024-12-03").status_code == 400  # avant l'embauche

    assert request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-04").status_code == 201
    assert request_leave(rh_client, employee, paid_leave, "2026-03-04", "2026-03-05").status_code == 400  # chevauchement


@pytest.mark.django_db
def test_balance_limits_paid_leave_and_counts_pending_requests(rh_client, employee, paid_leave, sick_leave):
    # 19 jours ouvrés demandés pour 18 disponibles
    too_long = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-26")
    assert too_long.status_code == 400 and "leave_type" in too_long.json()

    assert request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-25").status_code == 201  # 18 jours
    assert request_leave(rh_client, employee, paid_leave, "2026-04-01", "2026-04-01").status_code == 400  # plus de solde

    # un type sans plafond n'est pas limité
    assert request_leave(rh_client, employee, sick_leave, "2026-05-04", "2026-06-30").status_code == 201


@pytest.mark.django_db
def test_approval_uses_balance_and_marks_attendance(rh_client, rh_user, employee, paid_leave):
    leave = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-06").json()

    approved = rh_client.post(f"{URL}{leave['id']}/approve/")

    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["decided_by_name"] == rh_user.full_name
    balance = LeaveBalance.objects.get(employee=employee, leave_type=paid_leave, year=2026)
    assert (balance.used_days, balance.remaining_days) == (5, 13)
    assert Attendance.objects.filter(employee=employee, status="leave").count() == 5

    listed = rh_client.get("/api/hr/leave-balances/", {"employee": employee.pk, "year": 2026}).json()
    assert listed["results"][0]["remaining_days"] == "13.0"
    assert rh_client.post(f"{URL}{leave['id']}/approve/").status_code == 409


@pytest.mark.django_db
def test_nobody_approves_their_own_leave(rh_client, rh_user, make_employee, paid_leave):
    me = make_employee("Rachel", "RH", user=rh_user)
    leave = request_leave(rh_client, me, paid_leave, "2026-03-02", "2026-03-03").json()

    assert rh_client.post(f"{URL}{leave['id']}/approve/").status_code == 403
    assert LeaveRequest.objects.get(pk=leave["id"]).status == "pending"


@pytest.mark.django_db
def test_approval_refused_when_attendance_already_recorded(rh_client, employee, paid_leave):
    Attendance.objects.create(employee=employee, date=date(2026, 3, 4), status="present")
    leave = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-06").json()

    assert rh_client.post(f"{URL}{leave['id']}/approve/").status_code == 409
    assert LeaveRequest.objects.get(pk=leave["id"]).status == "pending"
    assert not Attendance.objects.filter(status="leave").exists()


@pytest.mark.django_db
def test_suspension_blocks_new_and_pending_requests(rh_client, rh_user, employee, paid_leave):
    pending = request_leave(rh_client, employee, paid_leave, "2026-03-09", "2026-03-10").json()
    Sanction.objects.create(
        employee=employee, sanction_type="suspension", reason="Faute",
        start_date=date(2026, 3, 9), end_date=date(2026, 3, 13), issued_by=rh_user,
    )

    assert request_leave(rh_client, employee, paid_leave, "2026-03-11", "2026-03-12").status_code == 400
    assert rh_client.post(f"{URL}{pending['id']}/approve/").status_code == 409


@pytest.mark.django_db
def test_reject_and_cancel_pending(rh_client, employee, paid_leave):
    first = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-03").json()
    second = request_leave(rh_client, employee, paid_leave, "2026-03-09", "2026-03-10").json()

    assert rh_client.post(f"{URL}{first['id']}/reject/").json()["status"] == "rejected"
    assert rh_client.post(f"{URL}{second['id']}/cancel/").json()["status"] == "cancelled"
    assert rh_client.post(f"{URL}{first['id']}/cancel/").status_code == 409


@pytest.mark.django_db
def test_cancelling_an_approved_future_leave_restores_everything(rh_client, employee, paid_leave):
    monday = future_monday()
    leave = request_leave(rh_client, employee, paid_leave, monday, monday).json()
    rh_client.post(f"{URL}{leave['id']}/approve/")
    assert Attendance.objects.filter(status="leave").count() == 1

    cancelled = rh_client.post(f"{URL}{leave['id']}/cancel/")

    assert cancelled.json()["status"] == "cancelled"
    assert not Attendance.objects.filter(status="leave").exists()
    balance = LeaveBalance.objects.get(employee=employee, leave_type=paid_leave, year=monday.year)
    assert balance.used_days == 0


@pytest.mark.django_db
def test_a_leave_already_started_cannot_be_cancelled(rh_client, employee, paid_leave):
    leave = request_leave(rh_client, employee, paid_leave, "2026-03-02", "2026-03-03").json()
    rh_client.post(f"{URL}{leave['id']}/approve/")

    assert rh_client.post(f"{URL}{leave['id']}/cancel/").status_code == 409


@pytest.mark.django_db
def test_leave_types_are_seeded(rh_client):
    names = {t["name"]: t["days_per_year"] for t in rh_client.get("/api/hr/leave-types/").json()["results"]}
    assert names == {"Congé payé": 18, "Congé maladie": 0, "Congé sans solde": 0}
