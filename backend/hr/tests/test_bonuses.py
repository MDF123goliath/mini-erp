from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from hr import services
from hr.models import AnnualBonus, Attendance
from settings_app.models import BonusRule
from settings_app.services import working_days

URL = "/api/hr/bonuses/"
# Lundi à vendredi de 2025 (calendrier par défaut, sans jours fériés)
YEAR_DAYS = [
    date(2025, 1, 1) + timedelta(days=i)
    for i in range(365)
    if (date(2025, 1, 1) + timedelta(days=i)).weekday() < 5
]


def attend(employee, days):
    Attendance.objects.bulk_create(
        [Attendance(employee=employee, date=d, status="present", check_in=time(8, 0)) for d in days]
    )


def rule(name="Prime", rule_type="fixed", value="50000", **extra):
    return BonusRule.objects.create(name=name, rule_type=rule_type, value=value, **extra)


def compute(client, year=2025):
    return client.post(f"{URL}compute/", {"year": year}, format="json")


@pytest.fixture
def team(make_employee):
    """Une employée parfaitement assidue et un employé présent un jour sur deux."""
    assiduous = make_employee("Ada", "Assidue")
    half = make_employee("Hal", "Absent")
    attend(assiduous, YEAR_DAYS)
    attend(half, YEAR_DAYS[::2])
    return assiduous, half


@pytest.mark.django_db
def test_attendance_threshold_decides_eligibility(rh_client, team):
    rule(min_attendance_pct="90")

    response = compute(rh_client)

    assert response.status_code == 200
    bonuses = response.json()
    assert [b["employee_name"] for b in bonuses] == ["Ada Assidue"]
    assert bonuses[0]["amount"] == "50000.00"
    assert bonuses[0]["status"] == "draft"
    assert bonuses[0]["computed_details"]["attendance_rate"] == 100.0
    assert bonuses[0]["computed_details"]["rule"] == "Prime"


@pytest.mark.django_db
def test_percent_of_salary(rh_client, team):
    rule(rule_type="percent_salary", value="50")  # un demi-mois de salaire

    amounts = {b["employee_name"]: b["amount"] for b in compute(rh_client).json()}

    assert amounts == {"Ada Assidue": "50000.00", "Hal Absent": "50000.00"}


@pytest.mark.django_db
def test_attendance_based_amount_is_proportional(rh_client, team):
    rule(rule_type="attendance_based", value="60000")

    bonuses = {b["employee_name"]: b for b in compute(rh_client).json()}

    assert bonuses["Ada Assidue"]["amount"] == "60000.00"
    rate = bonuses["Hal Absent"]["computed_details"]["attendance_rate"]
    assert 49 < rate < 51
    assert float(bonuses["Hal Absent"]["amount"]) == pytest.approx(60000 * rate / 100, abs=0.01)


@pytest.mark.django_db
def test_best_applicable_rule_wins(rh_client, team):
    rule("Petite prime", value="10000")
    rule("Treizième mois", rule_type="percent_salary", value="100")

    bonus = compute(rh_client).json()[0]

    assert (bonus["rule_name"], bonus["amount"]) == ("Treizième mois", "100000.00")


@pytest.mark.django_db
def test_seniority_requirement(rh_client, make_employee):
    recent = make_employee("Nina", "Nouvelle", hire_date=date(2025, 6, 1))
    attend(recent, working_days(date(2025, 6, 1), date(2025, 12, 31)))

    rule(min_seniority_months=12)
    assert compute(rh_client).json() == []

    BonusRule.objects.all().update(min_seniority_months=6)  # 6 mois au 31/12/2025
    assert len(compute(rh_client).json()) == 1


@pytest.mark.django_db
def test_role_specific_rule(rh_client, create_user, make_employee, roles):
    vendeur = make_employee("Vera", "Vendeuse", user=create_user("vera", role="Vendeur"))
    other = make_employee("Otto", "Autre", user=create_user("otto", role="Magasinier"))
    attend(vendeur, YEAR_DAYS)
    attend(other, YEAR_DAYS)
    rule("Prime vendeurs", role=roles["Vendeur"])

    assert [b["employee_name"] for b in compute(rh_client).json()] == ["Vera Vendeuse"]


@pytest.mark.django_db
def test_approved_leave_does_not_lower_the_rate(make_employee):
    employee = make_employee()
    leave_days, worked = YEAR_DAYS[:10], YEAR_DAYS[10:]
    Attendance.objects.bulk_create([Attendance(employee=employee, date=d, status="leave") for d in leave_days])
    attend(employee, worked)

    stats = services.period_stats([employee], date(2025, 1, 1), date(2025, 12, 31))[employee.pk]

    assert stats["attendance_rate"] == 100.0
    assert (stats["leave_days"], stats["absent_days"]) == (10, 0)


@pytest.mark.django_db
def test_dismissed_employees_get_no_bonus(rh_client, rh_user, team):
    assiduous, _ = team
    services.issue_sanction(employee=assiduous, issued_by=rh_user, sanction_type="dismissal",
                            reason="Faute", start_date=date(2026, 1, 5))
    rule()

    assert [b["employee_name"] for b in compute(rh_client).json()] == ["Hal Absent"]


@pytest.mark.django_db
def test_draft_is_recomputed_but_validated_bonus_is_frozen(rh_client, team):
    assiduous, half = team
    bonus_rule = rule(min_attendance_pct="90")
    compute(rh_client)
    bonus = AnnualBonus.objects.get(employee=assiduous)
    assert rh_client.post(f"{URL}{bonus.pk}/validate/").json()["status"] == "validated"

    bonus_rule.value = "70000"
    bonus_rule.save()
    attend(half, YEAR_DAYS[1::2])  # il devient parfaitement assidu
    recomputed = compute(rh_client).json()

    assert [b["employee_name"] for b in recomputed] == ["Hal Absent"]  # seul le brouillon est recalculé
    assert recomputed[0]["amount"] == "70000.00"
    bonus.refresh_from_db()
    assert str(bonus.amount) == "50000.00"


@pytest.mark.django_db
def test_validation_and_payment_workflow(rh_client, team):
    rule(min_attendance_pct="90")
    bonus_id = compute(rh_client).json()[0]["id"]

    assert rh_client.post(f"{URL}{bonus_id}/pay/").status_code == 409  # pas encore validée
    assert rh_client.post(f"{URL}{bonus_id}/validate/").status_code == 200
    assert rh_client.post(f"{URL}{bonus_id}/validate/").status_code == 409

    paid = rh_client.post(f"{URL}{bonus_id}/pay/").json()
    assert paid["status"] == "paid" and paid["paid_at"]
    assert rh_client.post(f"{URL}{bonus_id}/pay/").status_code == 409
    assert rh_client.get(URL, {"year": 2025, "status": "paid"}).json()["count"] == 1


@pytest.mark.django_db
def test_future_year_is_rejected(rh_client):
    assert compute(rh_client, timezone.localdate().year + 1).status_code == 400


@pytest.mark.django_db
def test_vendeur_has_no_access(api_client, create_user):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get(URL).status_code == 403
    assert compute(api_client).status_code == 403
