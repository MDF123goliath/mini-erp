from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from dashboard.tests.conftest import at
from inventory.models import Category, PurchaseOrder, PurchaseOrderLine, Supplier
from sales import services as sales_services
from sales.models import Customer, Invoice, Payment, PaymentMethod, Sale, SaleLine

URL = "/api/dashboard/report/"
PDF_URL = "/api/dashboard/report/pdf/"
Q1 = {"date_from": "2025-01-01", "date_to": "2025-03-31"}


def report(client, **params):
    return client.get(URL, params or Q1)


@pytest.fixture
def articles(make_article):
    return (
        make_article("A-1", price="10.00", purchase_price="4.00"),
        make_article("B-1", price="20.00", purchase_price="5.00"),
    )


@pytest.fixture
def pay(seller):
    def _pay(sale, amount):
        method = PaymentMethod.objects.first()
        return sales_services.record_payment(
            invoice_id=sale.invoice.pk, payment_method=method, amount=amount, user=seller
        )
    return _pay


@pytest.fixture
def sell(seller):
    """sell(date, [(article, qté)], customer=None, discount=0) : vente confirmée à la date donnée."""
    def _sell(when, lines, customer=None, discount=0):
        sale = sales_services.create_sale(
            seller=seller, sale_type="purchase", customer=customer, discount_amount=discount,
            lines=[{"article": a, "quantity": q} for a, q in lines],
        )
        Sale.objects.filter(pk=sale.pk).update(sale_date=when)
        sale.refresh_from_db()
        return sale
    return _sell


# ---------------------------------------------------------------------------
# Chiffre d'affaires et marge
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_summary_computes_revenue_cost_and_margin(admin_client, articles, sell, make_sale):
    a, b = articles
    sell(at(2025, 1, 10), [(a, 2), (b, 1)])             # 40 de CA, coût 8 + 5
    sell(at(2025, 2, 5), [(a, 1)], discount=2)          # 10 - 2 = 8 de CA, coût 4
    make_sale(at(2025, 2, 6), [(a, 9)], status="cancelled")   # exclue
    make_sale(at(2025, 2, 7), [(a, 9)], status="pending")     # réservation : exclue
    sell(at(2024, 12, 31), [(a, 7)])                    # hors période
    sell(at(2025, 4, 1), [(a, 7)])                      # hors période

    summary = report(admin_client).json()["summary"]

    assert summary["revenue"] == "48.00"
    assert summary["cost_of_goods"] == "17.00"
    assert summary["gross_margin"] == "31.00"
    assert summary["margin_rate"] == 64.6
    assert summary["sales_count"] == 2
    assert summary["average_basket"] == "24.00"


@pytest.mark.django_db
def test_cost_is_frozen_at_sale_time(admin_client, articles, sell):
    a, _ = articles
    sell(at(2025, 1, 10), [(a, 5)])  # coût 4 → marge 30

    a.purchase_price = Decimal("9.00")  # le fournisseur augmente ses prix après la vente
    a.save()

    summary = report(admin_client).json()["summary"]
    assert summary["gross_margin"] == "30.00"
    assert summary["cost_is_estimated"] is False


@pytest.mark.django_db
def test_sales_without_a_recorded_cost_fall_back_to_the_current_price(admin_client, articles, sell):
    a, _ = articles
    sale = sell(at(2025, 1, 10), [(a, 5)])
    SaleLine.objects.filter(sale=sale).update(unit_cost=None)  # vente d'avant l'enregistrement du coût

    summary = report(admin_client).json()["summary"]

    assert summary["cost_of_goods"] == "20.00"  # 5 x prix d'achat actuel (4)
    assert summary["cost_is_estimated"] is True


@pytest.mark.django_db
def test_empty_period_has_no_rate_and_no_division_by_zero(admin_client, articles):
    data = report(admin_client).json()

    assert data["summary"]["revenue"] == "0.00"
    assert data["summary"]["margin_rate"] is None
    assert data["summary"]["average_basket"] == "0.00"
    assert data["top_customers"] == [] and data["top_articles"] == []


@pytest.mark.django_db
def test_by_month_covers_every_month_of_the_period(admin_client, articles, sell):
    a, b = articles
    sell(at(2025, 1, 10), [(a, 2)])   # 20, marge 12
    sell(at(2025, 1, 20), [(b, 1)])   # 20, marge 15
    sell(at(2025, 3, 3), [(a, 1)])    # 10, marge 6

    months = report(admin_client).json()["by_month"]

    assert [m["month"] for m in months] == ["2025-01", "2025-02", "2025-03"]
    assert months[0] == {"month": "2025-01", "revenue": "40.00", "margin": "27.00", "count": 2}
    assert months[1] == {"month": "2025-02", "revenue": "0.00", "margin": "0.00", "count": 0}
    assert months[2]["revenue"] == "10.00"


@pytest.mark.django_db
def test_by_month_can_span_several_years(admin_client, articles, sell):
    a, _ = articles
    sell(at(2024, 12, 15), [(a, 1)])
    months = admin_client.get(URL, {"date_from": "2024-11-01", "date_to": "2025-02-28"}).json()["by_month"]

    assert [m["month"] for m in months] == ["2024-11", "2024-12", "2025-01", "2025-02"]
    assert months[1]["revenue"] == "10.00"


# ---------------------------------------------------------------------------
# Clients, articles, encaissements et créances
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_top_customers_are_ranked_by_revenue_with_what_they_still_owe(admin_client, articles, sell, pay):
    a, b = articles
    awa, paul = Customer.objects.create(name="Awa"), Customer.objects.create(name="Paul")
    big = sell(at(2025, 1, 10), [(b, 5)], customer=paul)    # 100
    sell(at(2025, 1, 12), [(a, 3)], customer=awa)           # 30
    sell(at(2025, 1, 14), [(a, 1)])                         # 10, client de passage
    pay(big, "60.00")                                       # Paul doit encore 40

    customers = report(admin_client).json()["top_customers"]

    assert [(c["name"], c["revenue"], c["sales_count"]) for c in customers] == [
        ("Paul", "100.00", 1), ("Awa", "30.00", 1), (None, "10.00", 1),
    ]
    assert customers[0]["balance_due"] == "40.00"
    assert customers[1]["balance_due"] == "30.00"


@pytest.mark.django_db
def test_top_articles_are_ranked_by_margin_not_by_quantity(admin_client, articles, sell):
    a, b = articles
    sell(at(2025, 1, 10), [(a, 10)])   # 100 de CA, marge 60
    sell(at(2025, 1, 11), [(b, 5)])    # 100 de CA, marge 75

    top = report(admin_client).json()["top_articles"]

    assert [(t["sku"], t["quantity"], t["margin"]) for t in top] == [("B-1", 5, "75.00"), ("A-1", 10, "60.00")]


@pytest.mark.django_db
def test_collected_counts_payments_received_in_the_period(admin_client, articles, sell, pay):
    a, _ = articles
    first, second = sell(at(2025, 1, 10), [(a, 5)]), sell(at(2025, 1, 11), [(a, 5)])  # 50 chacune
    inside = pay(first, "50.00")
    outside = pay(second, "20.00")
    Payment.objects.filter(pk=inside.pk).update(paid_at=at(2025, 2, 1))
    Payment.objects.filter(pk=outside.pk).update(paid_at=at(2025, 5, 1))

    summary = report(admin_client).json()["summary"]

    assert summary["collected"] == "50.00"
    assert summary["receivable"] == "30.00"  # reste dû sur la seconde facture
    assert inside.invoice_id != outside.invoice_id


@pytest.mark.django_db
def test_receivables_are_aged_and_only_unpaid_invoices_count(admin_client, articles, sell, pay):
    a, _ = articles
    today = timezone.localdate()
    ages = {"fresh": 5, "month": 45, "quarter": 75, "old": 200}
    invoices = {}
    for name, days in ages.items():
        sale = sell(at(2025, 1, 10), [(a, 1)])       # 10 chacune
        Invoice.objects.filter(pk=sale.invoice.pk).update(issue_date=today - timedelta(days=days))
        invoices[name] = sale
    settled = sell(at(2025, 1, 10), [(a, 1)])
    pay(settled, "10.00")                            # soldée : ne doit pas apparaître
    pay(invoices["old"], "4.00")                     # paiement partiel : reste 6

    receivables = report(admin_client).json()["receivables"]

    assert receivables["total"] == "36.00" and receivables["count"] == 4
    assert {b["key"]: (b["count"], b["amount"]) for b in receivables["buckets"]} == {
        "0-30": (1, "10.00"), "31-60": (1, "10.00"), "61-90": (1, "10.00"), "90+": (1, "6.00"),
    }
    assert [o["age_days"] for o in receivables["oldest"]] == [200, 75, 45, 5]
    assert receivables["oldest"][0]["balance"] == "6.00"
    assert receivables["as_of"] == today.isoformat()


# ---------------------------------------------------------------------------
# Stock et achats
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_stock_is_valued_by_category_and_ignores_inactive_articles(admin_client, make_article):
    paper = Category.objects.create(name="Papeterie")
    make_article("A-1", price="10.00", stock=10, purchase_price="4.00", category=paper)
    make_article("A-2", price="5.00", stock=20, purchase_price="2.00", category=paper)
    make_article("Z-1", price="8.00", stock=3, purchase_price="3.00")                      # sans catégorie
    make_article("OFF", price="9.00", stock=99, purchase_price="9.00", is_active=False)    # désactivé

    stock = report(admin_client).json()["stock"]

    assert (stock["units"], stock["cost_value"], stock["sale_value"]) == (33, "89.00", "224.00")
    assert [(c["name"], c["units"], c["cost_value"]) for c in stock["by_category"]] == [
        ("Papeterie", 30, "80.00"), (None, 3, "9.00"),
    ]


@pytest.mark.django_db
def test_low_stock_list_is_sorted_by_urgency(admin_client, make_article):
    make_article("OK", stock=50, alert_threshold=5)
    make_article("LOW-2", stock=4, alert_threshold=5)
    make_article("LOW-1", stock=0, alert_threshold=5)

    stock = report(admin_client).json()["stock"]

    assert stock["low_stock_count"] == 2
    assert [a["sku"] for a in stock["low_stock"]] == ["LOW-1", "LOW-2"]


@pytest.mark.django_db
def test_purchases_count_received_deliveries_and_open_orders(admin_client, make_article, make_delivery):
    item = make_article("A-1")
    make_delivery(date(2025, 2, 1), [(item, 10, "2.00")])                 # 20, dans la période
    make_delivery(date(2025, 2, 2), [(item, 5, "2.00")], received=False)  # pas reçue : ignorée
    make_delivery(date(2024, 6, 1), [(item, 100, "2.00")])                # hors période

    supplier = Supplier.objects.first()
    def order(reference, status, quantity, received):
        po = PurchaseOrder.objects.create(
            reference=reference, supplier=supplier, order_date=date(2025, 2, 1), status=status
        )
        PurchaseOrderLine.objects.create(
            purchase_order=po, article=item, quantity=quantity, received_quantity=received, unit_cost="3.00"
        )
    order("CMD-1", "ordered", 10, 0)    # reste 10 x 3 = 30
    order("CMD-2", "partial", 10, 4)    # reste 6 x 3 = 18
    order("CMD-3", "closed", 10, 4)     # clôturée : n'attend plus rien
    order("CMD-4", "cancelled", 10, 0)

    purchases = report(admin_client).json()["purchases"]

    assert (purchases["received_count"], purchases["received_cost"]) == (1, "20.00")
    assert (purchases["open_orders_count"], purchases["open_orders_remaining"]) == (2, "48.00")


# ---------------------------------------------------------------------------
# Période, droits, PDF
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_period_defaults_to_this_year_until_today(admin_client):
    today = timezone.localdate()

    period = admin_client.get(URL).json()["period"]

    assert period == {"from": date(today.year, 1, 1).isoformat(), "to": today.isoformat()}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "params",
    [
        {"date_from": "2025-03-01", "date_to": "2025-01-01"},   # à l'envers
        {"date_from": "2015-01-01", "date_to": "2025-01-01"},   # plus de cinq ans
        {"date_from": "pas-une-date"},
    ],
)
def test_invalid_periods_are_refused(admin_client, params):
    assert admin_client.get(URL, params).status_code == 400
    assert admin_client.get(PDF_URL, params).status_code == 400


@pytest.mark.django_db
def test_blocks_follow_the_roles_access(api_client, create_user, articles, sell):
    sell(at(2025, 1, 10), [(articles[0], 1)])

    def body_for(role):
        api_client.force_authenticate(create_user(f"u_{role}", role=role))
        response = report(api_client)
        assert response.status_code == 200
        return response.json()

    vendeur = body_for("Vendeur")           # ventes + articles en lecture
    assert vendeur["access"] == {"sales": True, "inventory": True}
    assert vendeur["summary"] is not None and vendeur["stock"] is not None

    magasinier = body_for("Magasinier")     # articles seulement : jamais de chiffre d'affaires
    assert magasinier["access"] == {"sales": False, "inventory": True}
    for block in ("summary", "by_month", "top_customers", "top_articles", "receivables"):
        assert magasinier[block] is None
    assert magasinier["stock"] is not None and magasinier["purchases"] is not None

    rh = body_for("RH")                     # ni ventes ni articles
    assert rh["access"] == {"sales": False, "inventory": False}
    assert all(rh[b] is None for b in ("summary", "stock", "purchases", "receivables"))


@pytest.mark.django_db
def test_requires_dashboard_access(api_client, create_user):
    from authentication.models import User
    from authentication.services import READ_ONLY, ensure_role

    no_dashboard = ensure_role("Sans tableau", "Ventes seulement", {"sales": READ_ONLY})
    api_client.force_authenticate(User.objects.create_user("x", "x@example.com", "S3cret-Passw0rd!", role=no_dashboard))
    assert api_client.get(URL).status_code == 403
    assert api_client.get(PDF_URL).status_code == 403

    api_client.force_authenticate(None)
    assert api_client.get(URL).status_code == 401


@pytest.mark.django_db
def test_pdf_is_a_real_pdf_named_after_the_period(admin_client, articles, sell, pay):
    a, _ = articles
    sell(at(2025, 1, 10), [(a, 2)], customer=Customer.objects.create(name="Awa"))
    pay(sell(at(2025, 2, 10), [(a, 1)]), "10.00")

    response = admin_client.get(PDF_URL, Q1)

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert "rapport-2025-01-01_2025-03-31.pdf" in response["Content-Disposition"]
    assert response.content.startswith(b"%PDF")


@pytest.mark.django_db
def test_pdf_works_with_partial_access_and_with_no_data(api_client, create_user):
    api_client.force_authenticate(create_user("marc", role="Magasinier"))  # pas de ventes : blocs ventes absents
    assert api_client.get(PDF_URL, Q1).content.startswith(b"%PDF")

    api_client.force_authenticate(create_user("rachel", role="RH"))         # aucun bloc
    assert api_client.get(PDF_URL, Q1).content.startswith(b"%PDF")


# ---------------------------------------------------------------------------
# Export Excel
# ---------------------------------------------------------------------------
XLSX_URL = "/api/dashboard/report/xlsx/"
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def workbook_from(response):
    from io import BytesIO

    from openpyxl import load_workbook

    return load_workbook(BytesIO(response.content))  # formules conservées (pas data_only)


def row_labelled(ws, label):
    return next(row for row in ws.iter_rows() if row[0].value == label)


@pytest.mark.django_db
def test_xlsx_is_a_workbook_named_after_the_period(admin_client, articles, sell):
    sell(at(2025, 1, 10), [(articles[0], 2)])

    response = admin_client.get(XLSX_URL, Q1)

    assert response.status_code == 200
    assert response["Content-Type"] == XLSX_TYPE
    assert "rapport-2025-01-01_2025-03-31.xlsx" in response["Content-Disposition"]
    assert workbook_from(response).sheetnames == [
        "Résumé", "Ventes par mois", "Clients", "Articles", "Créances", "Stock", "Achats",
    ]


@pytest.mark.django_db
def test_xlsx_figures_are_numbers_and_derived_cells_are_formulas(admin_client, articles, sell):
    a, b = articles
    sell(at(2025, 1, 10), [(a, 2), (b, 1)])   # CA 40, coût 13
    sell(at(2025, 3, 3), [(a, 1)])            # CA 10, coût 4

    wb = workbook_from(admin_client.get(XLSX_URL, Q1))

    summary = wb["Résumé"]
    revenue, cost = row_labelled(summary, "Chiffre d'affaires")[1], row_labelled(summary, "Coût des marchandises vendues")[1]
    assert (revenue.value, cost.value) == (Decimal("50"), Decimal("17"))
    assert isinstance(revenue.value, (int, float, Decimal))
    margin = row_labelled(summary, "Marge brute")[1]
    assert margin.value == f"=B{revenue.row}-B{cost.row}"
    assert row_labelled(summary, "Taux de marge")[1].value.startswith("=IF(")

    months = wb["Ventes par mois"]
    assert [c.value for c in months["A"][1:4]] == ["2025-01", "2025-02", "2025-03"]
    total = row_labelled(months, "Total")
    assert total[1].value == "=SUM(B2:B4)" and total[2].value == "=SUM(C2:C4)" and total[3].value == "=SUM(D2:D4)"
    assert months["C2"].value == Decimal("40")


@pytest.mark.django_db
def test_xlsx_only_contains_the_sheets_the_role_may_see(api_client, create_user, articles, sell):
    sell(at(2025, 1, 10), [(articles[0], 1)])

    api_client.force_authenticate(create_user("marc", role="Magasinier"))
    assert workbook_from(api_client.get(XLSX_URL, Q1)).sheetnames == ["Résumé", "Stock", "Achats"]

    api_client.force_authenticate(create_user("rachel", role="RH"))
    wb = workbook_from(api_client.get(XLSX_URL, Q1))
    assert wb.sheetnames == ["Résumé"]  # le chiffre d'affaires n'apparaît nulle part
    assert "Chiffre d'affaires" not in [c.value for c in wb["Résumé"]["A"]]


@pytest.mark.django_db
def test_xlsx_handles_an_empty_period(admin_client, articles):
    wb = workbook_from(admin_client.get(XLSX_URL, Q1))

    assert wb["Clients"].max_row == 1  # en-têtes seulement
    assert row_labelled(wb["Résumé"], "Nombre de ventes")[1].value == 0


@pytest.mark.django_db
def test_xlsx_shares_the_period_and_access_rules_of_the_report(api_client, create_user, admin_client):
    assert admin_client.get(XLSX_URL, {"date_from": "2025-03-01", "date_to": "2025-01-01"}).status_code == 400

    from authentication.models import User
    from authentication.services import READ_ONLY, ensure_role

    role = ensure_role("Sans tableau 2", "Ventes seulement", {"sales": READ_ONLY})
    api_client.force_authenticate(User.objects.create_user("y", "y@example.com", "S3cret-Passw0rd!", role=role))
    assert api_client.get(XLSX_URL).status_code == 403
    api_client.force_authenticate(None)
    assert api_client.get(XLSX_URL).status_code == 401
