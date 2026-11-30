from datetime import date, timedelta

import pytest
from django.utils import timezone

from hr.models import Employee, LeaveRequest
from hr.services import issue_sanction

URL = "/api/hr/sanctions/"


def sanction(client, employee, kind, **extra):
    return client.post(
        URL,
        {"employee": employee.pk, "sanction_type": kind, "reason": "Motif", "start_date": "2026-03-02", **extra},
        format="json",
    )


@pytest.mark.django_db
def test_warning_ignores_end_date(rh_client, rh_user, employee):
    response = sanction(rh_client, employee, "warning", end_date="2026-03-10")

    assert response.status_code == 201, response.json()
    assert response.json()["end_date"] is None
    assert response.json()["issued_by_name"] == rh_user.full_name
    assert response.json()["sanction_type_label"] == "Avertissement"


@pytest.mark.django_db
def test_suspension_needs_a_valid_period(rh_client, employee):
    assert sanction(rh_client, employee, "suspension").status_code == 400
    assert sanction(rh_client, employee, "suspension", end_date="2026-03-01").status_code == 400
    assert sanction(rh_client, employee, "suspension", end_date="2026-03-04").status_code == 201
    assert sanction(rh_client, employee, "suspension", end_date="2026-03-03").status_code == 400  # chevauchement


@pytest.mark.django_db
def test_suspension_cannot_overlap_an_approved_leave(rh_client, employee, paid_leave):
    LeaveRequest.objects.create(
        employee=employee, leave_type=paid_leave, start_date=date(2026, 3, 3),
        end_date=date(2026, 3, 3), days_count=1, status="approved",
    )
    assert sanction(rh_client, employee, "suspension", end_date="2026-03-04").status_code == 409


@pytest.mark.django_db
def test_suspension_in_progress_is_reflected_on_the_employee(rh_client, employee):
    today = timezone.localdate()
    response = rh_client.post(
        URL,
        {"employee": employee.pk, "sanction_type": "suspension", "reason": "Retards",
         "start_date": (today - timedelta(days=1)).isoformat(),
         "end_date": (today + timedelta(days=1)).isoformat()},
        format="json",
    )
    assert response.status_code == 201

    detail = rh_client.get(f"/api/hr/employees/{employee.pk}/").json()
    assert (detail["status"], detail["current_status"]) == ("active", "suspended")


@pytest.mark.django_db
def test_sanction_before_hire_date_is_rejected(rh_client, employee):
    assert sanction(rh_client, employee, "warning", start_date="2024-01-01").status_code == 400


@pytest.mark.django_db
def test_dismissal_closes_the_employee_and_their_account(
    rh_client, api_client, create_user, make_employee, password
):
    account = create_user("paul")
    employee = make_employee(user=account)
    tokens = api_client.post("/api/auth/login/", {"username": "paul", "password": password}, format="json").json()

    response = sanction(rh_client, employee, "dismissal", end_date="2026-03-09")

    assert response.status_code == 201
    assert response.json()["end_date"] is None
    employee.refresh_from_db()
    account.refresh_from_db()
    assert (employee.status, employee.dismissal_date) == ("dismissed", date(2026, 3, 2))
    assert account.is_active is False
    api_client.credentials()
    assert api_client.post("/api/auth/login/", {"username": "paul", "password": password}, format="json").status_code == 401
    assert api_client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code == 401
    assert rh_client.get("/api/hr/employees/", {"current_status": "dismissed"}).json()["count"] == 1


@pytest.mark.django_db
def test_dismissal_cancels_pending_and_future_leaves(rh_user, employee, paid_leave):
    pending = LeaveRequest.objects.create(
        employee=employee, leave_type=paid_leave, start_date=date(2026, 3, 9),
        end_date=date(2026, 3, 10), days_count=2,
    )
    LeaveRequest.objects.create(
        employee=employee, leave_type=paid_leave, start_date=date(2026, 3, 16),
        end_date=date(2026, 3, 16), days_count=1, status="approved",
    )

    issue_sanction(employee=employee, issued_by=rh_user, sanction_type="dismissal",
                   reason="Faute grave", start_date=date(2026, 3, 2))

    pending.refresh_from_db()
    assert pending.status == "cancelled"
    assert set(employee.leave_requests.values_list("status", flat=True)) == {"cancelled"}


@pytest.mark.django_db
def test_no_sanction_for_a_dismissed_employee(rh_client, rh_user, employee):
    issue_sanction(employee=employee, issued_by=rh_user, sanction_type="dismissal",
                   reason="Faute", start_date=date(2026, 3, 2))

    assert sanction(rh_client, employee, "warning", start_date="2026-03-10").status_code == 400
    assert Employee.objects.get(pk=employee.pk).status == "dismissed"


@pytest.mark.django_db
def test_sanctions_are_a_permanent_record(api_client, create_user, rh_client, employee):
    created = sanction(rh_client, employee, "warning").json()
    api_client.force_authenticate(create_user("awa", role="Admin"))

    assert api_client.patch(f"{URL}{created['id']}/", {}, format="json").status_code == 405
    assert api_client.delete(f"{URL}{created['id']}/").status_code == 405
    assert api_client.get(URL, {"sanction_type": "warning"}).json()["count"] == 1
