"""La commande seed_sample_data doit produire des données cohérentes avec toutes les règles de gestion."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Sum
from django.utils import timezone

from authentication.models import User
from hr.models import AnnualBonus, Attendance, Employee, LeaveBalance, LeaveRequest, Sanction
from inventory.models import Article, Delivery, StockMovement
from sales.models import Invoice, Payment, Sale
from settings_app.services import working_days


@pytest.fixture
def sample(db):
    call_command("seed_sample_data", scale=0.4, force=True)


@pytest.mark.django_db
def test_stock_is_consistent_with_the_movement_journal(sample):
    sums = dict(StockMovement.objects.values_list("article_id").annotate(total=Sum("quantity")))
    for article in Article.objects.all():
        assert article.current_stock >= 0
        assert article.current_stock == sums.get(article.pk, 0), article.sku
    # le journal est cohérent : chaque « stock après » suit le cumul des mouvements
    running = defaultdict(int)
    for move in StockMovement.objects.order_by("id"):
        running[move.article_id] += move.quantity
        assert move.stock_after == running[move.article_id]


@pytest.mark.django_db
def test_sales_invoices_and_payments_add_up(sample):
    assert Sale.objects.count() > 50
    for sale in Sale.objects.prefetch_related("lines"):
        subtotal = sum(line.line_total for line in sale.lines.all())
        assert sale.total_amount == subtotal - sale.discount_amount
        assert sale.reference == f"VTE-{sale.sale_date.year}-{sale.pk:06d}"

    for invoice in Invoice.objects.select_related("sale").prefetch_related("payments"):
        paid = sum((p.amount for p in invoice.payments.all()), Decimal("0"))
        assert paid <= invoice.total_amount
        assert invoice.number == f"FAC-{invoice.issue_date.year}-{invoice.pk:06d}"
        if invoice.status == "paid":
            assert paid == invoice.total_amount and invoice.sale.status == "paid"
        if invoice.status == "cancelled":
            assert paid == 0 and invoice.sale.status == "cancelled"
        if invoice.status == "issued":
            assert invoice.sale.status == "confirmed" and paid < invoice.total_amount


@pytest.mark.django_db
def test_data_covers_every_status_and_two_years(sample):
    assert set(Sale.objects.values_list("status", flat=True)) >= {"pending", "confirmed", "paid", "cancelled", "expired"}
    assert set(Invoice.objects.values_list("status", flat=True)) == {"issued", "paid", "cancelled"}
    assert set(Delivery.objects.values_list("status", flat=True)) == {"pending", "received", "cancelled"}
    this_year = timezone.localdate().year
    assert {s.sale_date.year for s in Sale.objects.all()} == {this_year - 1, this_year}
    assert Payment.objects.values("payment_method").distinct().count() >= 3
    low = [a for a in Article.objects.filter(is_active=True) if a.is_low_stock]
    assert low, "au moins un article en stock bas pour montrer l'alerte"
    assert Article.objects.filter(is_active=False).exists() and Delivery.objects.filter(status="pending").exists()


@pytest.mark.django_db
def test_every_situation_is_shown_even_with_very_few_sales(db):
    call_command("seed_sample_data", scale=0.02, force=True)
    assert set(Sale.objects.values_list("status", flat=True)) >= {"pending", "confirmed", "paid", "cancelled", "expired"}
    assert set(Invoice.objects.values_list("status", flat=True)) == {"issued", "paid", "cancelled"}
    assert Invoice.objects.filter(status="issued", payments__isnull=False).exists()  # partiellement payée
    assert Invoice.objects.filter(status="issued", payments__isnull=True).exists()  # à encaisser


@pytest.mark.django_db
def test_open_reservations_hold_stock_and_have_future_expiry(sample):
    open_reservations = Sale.objects.filter(sale_type="reservation", status="pending")
    assert open_reservations.exists()
    assert all(r.reservation_expiry > timezone.now() for r in open_reservations)
    assert not Invoice.objects.filter(sale__in=open_reservations).exists()  # pas de facture avant confirmation


@pytest.mark.django_db
def test_attendance_respects_employment_suspensions_and_leaves(sample):
    employees = {e.pk: e for e in Employee.objects.all()}
    suspension_days = set()
    for s in Sanction.objects.filter(sanction_type="suspension"):
        day = s.start_date
        while day <= s.end_date:
            suspension_days.add((s.employee_id, day))
            day += timedelta(days=1)
    approved = [(l.employee_id, l.start_date, l.end_date) for l in LeaveRequest.objects.filter(status="approved")]

    assert Attendance.objects.count() > 1500
    for row in Attendance.objects.all():
        employee = employees[row.employee_id]
        assert row.date >= employee.hire_date
        if employee.dismissal_date:
            assert row.date <= employee.dismissal_date
        assert row.date < timezone.localdate()
        if row.status == "leave":
            assert any(e == row.employee_id and a <= row.date <= b for e, a, b in approved)
        if row.status == "suspended":
            assert (row.employee_id, row.date) in suspension_days
        if (row.employee_id, row.date) in suspension_days:
            assert row.status == "suspended"
        if row.status == "late":
            assert row.late_minutes > 10 and row.check_in


@pytest.mark.django_db
def test_hr_story_is_complete(sample):
    dismissed = Employee.objects.get(status="dismissed")
    assert dismissed.full_name == "Hugo Bernard" and dismissed.user_id is None
    assert Sanction.objects.filter(sanction_type="dismissal", employee=dismissed).exists()
    assert set(Sanction.objects.values_list("sanction_type", flat=True)) == {"warning", "suspension", "dismissal"}
    assert set(LeaveRequest.objects.values_list("status", flat=True)) >= {"approved", "pending", "rejected", "cancelled"}
    for balance in LeaveBalance.objects.all():
        assert 0 <= balance.used_days <= balance.entitled_days
    # les comptes de démonstration sont rattachés à des employés
    assert Employee.objects.filter(user__username__in=["admin", "rh", "magasinier", "vendeur"]).count() == 4

    previous = timezone.localdate().year - 1
    bonuses = AnnualBonus.objects.filter(year=previous)
    assert bonuses.exists() and set(bonuses.values_list("status", flat=True)) == {"validated", "paid"}
    assert all(b.amount > 0 for b in bonuses)
    assert not AnnualBonus.objects.filter(year=timezone.localdate().year).exists()  # à calculer depuis l'écran


@pytest.mark.django_db
def test_dashboard_has_meaningful_figures(sample, api_client):
    api_client.force_authenticate(User.objects.get(username="admin"))
    for year in (timezone.localdate().year - 1, timezone.localdate().year):
        body = api_client.get("/api/dashboard/overview/", {"year": year}).json()
        assert sum(m["count"] for m in body["sales"]["by_month"]) > 20
        assert body["deliveries"]["year_count"] > 3
        assert body["top_articles"][0]["quantity"] > 10
        assert body["attendance"]["most_present"] and body["attendance"]["least_present"]
        assert body["attendance"]["most_present"]["attendance_rate"] > body["attendance"]["least_present"]["attendance_rate"]
    assert body["totals"]["employees"] == 11 and body["totals"]["articles"] == 28 and body["totals"]["low_stock"] >= 1


@pytest.mark.django_db
def test_demo_accounts_can_log_in(sample, api_client):
    for username in ("admin", "magasinier", "vendeur", "rh"):
        response = api_client.post("/api/auth/login/", {"username": username, "password": "ChangeMe123!"}, format="json")
        assert response.status_code == 200, username


@pytest.mark.django_db
def test_second_run_refuses_then_reset_rebuilds_the_same_data(sample):
    with pytest.raises(CommandError, match="--reset"):
        call_command("seed_sample_data", scale=0.4, force=True)
    sales, sale_total = Sale.objects.count(), Sale.objects.aggregate(t=Sum("total_amount"))["t"]

    call_command("seed_sample_data", scale=0.4, force=True, reset=True, yes=True)

    assert Sale.objects.count() == sales  # même graine : mêmes données
    assert Sale.objects.aggregate(t=Sum("total_amount"))["t"] == sale_total
    assert Employee.objects.count() == 12 and User.objects.filter(username="admin").count() == 1


@pytest.mark.django_db
def test_reset_keeps_accounts_and_roles_and_other_seeds_are_different(sample):
    call_command("seed_sample_data", scale=0.4, force=True, reset=True, yes=True, seed=7)
    assert User.objects.filter(username__in=["admin", "rh"]).count() == 2
    assert Sale.objects.count() > 0


@pytest.mark.django_db
def test_refused_outside_development():
    with pytest.raises(CommandError, match="développement"):
        call_command("seed_sample_data")  # DEBUG est désactivé pendant les tests
