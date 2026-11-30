from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from hr import services
from hr.models import AnnualBonus, Attendance, LeaveType
from settings_app.services import working_days

URL = "/api/hr/employees/"


def attend_all(employee, days):
    Attendance.objects.bulk_create(
        [Attendance(employee=employee, date=d, status="present", check_in=time(8, 0)) for d in days]
    )


@pytest.mark.django_db
def test_full_month_presence_pays_full_base_salary(make_employee):
    employee = make_employee(hire_date=date(2025, 1, 1), base_salary="220000")
    days = working_days(date(2026, 3, 1), date(2026, 3, 31))
    attend_all(employee, days)

    payslip = services.compute_payslip(employee, 2026, 3, today=date(2026, 3, 31))

    assert payslip["absence_deduction"] == Decimal("0.00")
    assert payslip["net_salary"] == Decimal("220000.00")


@pytest.mark.django_db
def test_absences_suspensions_and_unpaid_leave_are_deducted(
    rh_user, make_employee, paid_leave
):
    employee = make_employee(hire_date=date(2025, 1, 1), base_salary="220000")
    days = working_days(date(2026, 3, 1), date(2026, 3, 31))  # 22 jours ouvrés -> 10 000 / jour
    unpaid_type = LeaveType.objects.get(name="Congé sans solde")

    # 1 jour congé payé, 1 jour sans solde, 2 jours mise à pied, 1 jour absent (= 18 jours présents)
    paid = services.create_leave_request(
        employee=employee, leave_type=paid_leave, start_date=days[0], end_date=days[0]
    )
    services.approve_leave(paid.pk, rh_user)
    unpaid = services.create_leave_request(
        employee=employee, leave_type=unpaid_type, start_date=days[1], end_date=days[1]
    )
    services.approve_leave(unpaid.pk, rh_user)
    services.issue_sanction(
        employee=employee, issued_by=rh_user, sanction_type="suspension",
        reason="Retards", start_date=days[2], end_date=days[3],
    )
    attend_all(employee, days[5:])  # days[4] non saisi -> absent

    payslip = services.compute_payslip(employee, 2026, 3, today=date(2026, 3, 31))

    assert payslip["paid_leave_days"] == 1
    assert (payslip["unpaid_leave_days"], payslip["suspended_days"], payslip["absent_days"]) == (1, 2, 1)
    assert payslip["absence_deduction"] == Decimal("40000.00")
    assert payslip["net_salary"] == Decimal("180000.00")


@pytest.mark.django_db
def test_mid_month_hire_and_paid_bonus(make_employee):
    days = working_days(date(2026, 3, 1), date(2026, 3, 31))
    mid = days[len(days) // 2]
    employee = make_employee(hire_date=mid, base_salary="220000")
    attend_all(employee, [d for d in days if d >= mid])

    bonus = AnnualBonus.objects.create(
        employee=employee, year=2025, amount="50000.00", status="paid",
        paid_at=timezone.make_aware(timezone.datetime(2026, 3, 25, 10, 0)),
    )

    payslip = services.compute_payslip(employee, 2026, 3, today=date(2026, 3, 31))

    assert payslip["prorated_salary"] == Decimal("110000.00")
    assert payslip["bonus_amount"] == Decimal("50000.00")
    assert payslip["net_salary"] == Decimal("160000.00")


@pytest.mark.django_db
def test_payslip_pdf_endpoint_and_validation(rh_client, api_client, create_user, employee):
    pdf = rh_client.get(f"{URL}{employee.pk}/payslip/", {"year": 2026, "month": 3})
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert employee.matricule in pdf["Content-Disposition"]
    assert pdf.content.startswith(b"%PDF")

    assert rh_client.get(f"{URL}{employee.pk}/payslip/", {"year": 2026, "month": 13}).status_code == 400
    assert rh_client.get(f"{URL}{employee.pk}/payslip/", {"year": 2024, "month": 12}).status_code == 400

    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get(f"{URL}{employee.pk}/payslip/", {"year": 2026, "month": 3}).status_code == 403