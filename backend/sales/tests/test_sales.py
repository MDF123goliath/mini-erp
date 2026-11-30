import re
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from inventory.models import StockMovement
from sales.models import Invoice, Sale
from sales.services import expire_reservations
from sales.tests.conftest import purchase, reservation

SALES = "/api/sales/sales/"


@pytest.mark.django_db
def test_purchase_confirms_sale_issues_invoice_and_takes_stock(
    vendeur_client, vendeur, stylo, cahier, customer
):
    response = purchase(
        vendeur_client, [(stylo, 3), (cahier, 2)], customer=customer.pk, discount_amount="5.00"
    )

    assert response.status_code == 201, response.json()
    body = response.json()
    assert re.fullmatch(r"VTE-\d{4}-\d{6}", body["reference"])
    assert body["status"] == "confirmed"
    assert body["seller_name"] == vendeur.full_name
    assert body["customer_name"] == "Boutique Soleil"
    # 3 x 10 + 2 x 25 - 5 de remise
    assert body["total_amount"] == "75.00"
    assert body["invoice"]["number"].startswith("FAC-")
    assert body["invoice"]["status"] == "issued"
    assert body["invoice"]["balance"] == "75.00"

    stylo.refresh_from_db()
    cahier.refresh_from_db()
    assert (stylo.current_stock, cahier.current_stock) == (47, 3)
    movements = StockMovement.objects.filter(movement_type="out_sale")
    assert sorted(m.quantity for m in movements) == [-3, -2]


@pytest.mark.django_db
def test_unit_price_is_taken_from_the_article_and_frozen(vendeur_client, stylo):
    response = vendeur_client.post(
        SALES,
        {"sale_type": "purchase", "lines": [{"article": stylo.pk, "quantity": 1, "unit_price": "0.01"}]},
        format="json",
    )
    assert response.json()["lines"][0]["unit_price"] == "10.00"  # le prix envoyé est ignoré

    stylo.sale_price = "99.00"
    stylo.save()
    sale = vendeur_client.get(f"{SALES}{response.json()['id']}/").json()
    assert sale["lines"][0]["unit_price"] == "10.00"


@pytest.mark.django_db
def test_insufficient_stock_rolls_everything_back(vendeur_client, stylo, cahier):
    response = purchase(vendeur_client, [(stylo, 10), (cahier, 6)])  # cahier : 5 en stock

    assert response.status_code == 400
    assert "CAH-001" in str(response.json()["lines"])
    stylo.refresh_from_db()
    assert stylo.current_stock == 50  # la ligne valide est annulée aussi
    assert Sale.objects.count() == 0
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_sale_validation(vendeur_client, stylo):
    assert purchase(vendeur_client, []).status_code == 400
    assert purchase(vendeur_client, [(stylo, 1), (stylo, 2)]).status_code == 400
    assert purchase(vendeur_client, [(stylo, 0)]).status_code == 400
    assert purchase(vendeur_client, [(stylo, 1)], discount_amount="11.00").status_code == 400
    assert purchase(vendeur_client, [(stylo, 1)], discount_amount="-1").status_code == 400
    assert Sale.objects.count() == 0

    stylo.is_active = False
    stylo.save()
    assert purchase(vendeur_client, [(stylo, 1)]).status_code == 400


@pytest.mark.django_db
def test_reservation_holds_stock_without_invoice_until_confirmed(vendeur_client, stylo):
    expiry = timezone.now() + timedelta(days=2)

    created = reservation(vendeur_client, [(stylo, 8)], expiry)
    assert created.status_code == 201, created.json()
    assert created.json()["status"] == "pending"
    assert created.json()["invoice"] is None
    stylo.refresh_from_db()
    assert stylo.current_stock == 42
    assert StockMovement.objects.filter(movement_type="reservation").count() == 1

    confirmed = vendeur_client.post(f"{SALES}{created.json()['id']}/confirm/")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["invoice"]["total_amount"] == "80.00"
    stylo.refresh_from_db()
    assert stylo.current_stock == 42  # déjà sorti, pas de second mouvement


@pytest.mark.django_db
def test_reservation_needs_a_future_expiry(vendeur_client, stylo):
    missing = vendeur_client.post(
        SALES,
        {"sale_type": "reservation", "lines": [{"article": stylo.pk, "quantity": 1}]},
        format="json",
    )
    past = reservation(vendeur_client, [(stylo, 1)], timezone.now() - timedelta(hours=1))

    assert missing.status_code == 400
    assert past.status_code == 400


@pytest.mark.django_db
def test_cancel_pending_reservation_releases_stock(vendeur_client, stylo):
    created = reservation(vendeur_client, [(stylo, 8)], timezone.now() + timedelta(days=1)).json()

    cancelled = vendeur_client.post(f"{SALES}{created['id']}/cancel/")

    assert cancelled.json()["status"] == "cancelled"
    stylo.refresh_from_db()
    assert stylo.current_stock == 50
    assert StockMovement.objects.filter(movement_type="release").count() == 1


@pytest.mark.django_db
def test_expired_reservation_cannot_be_confirmed_and_is_released(vendeur_client, stylo):
    created = reservation(vendeur_client, [(stylo, 8)], timezone.now() + timedelta(days=1)).json()
    Sale.objects.filter(pk=created["id"]).update(reservation_expiry=timezone.now() - timedelta(minutes=1))

    assert vendeur_client.post(f"{SALES}{created['id']}/confirm/").status_code == 409

    assert expire_reservations() == 1
    assert expire_reservations() == 0  # idempotent
    assert Sale.objects.get(pk=created["id"]).status == "expired"
    stylo.refresh_from_db()
    assert stylo.current_stock == 50


@pytest.mark.django_db
def test_expiry_command_and_automatic_release_when_selling(vendeur_client, stylo, cahier):
    # Réservation qui bloque tout le stock des cahiers, puis échue.
    held = reservation(vendeur_client, [(cahier, 5)], timezone.now() + timedelta(days=1)).json()
    Sale.objects.filter(pk=held["id"]).update(reservation_expiry=timezone.now() - timedelta(minutes=1))

    # Une nouvelle vente libère d'abord le stock des réservations échues.
    assert purchase(vendeur_client, [(cahier, 5)]).status_code == 201
    assert Sale.objects.get(pk=held["id"]).status == "expired"

    other = reservation(vendeur_client, [(stylo, 1)], timezone.now() + timedelta(days=1)).json()
    Sale.objects.filter(pk=other["id"]).update(reservation_expiry=timezone.now() - timedelta(minutes=1))
    call_command("expire_reservations")
    assert Sale.objects.get(pk=other["id"]).status == "expired"


@pytest.mark.django_db
def test_cancel_unpaid_sale_restores_stock_and_cancels_invoice(vendeur_client, stylo):
    sale = purchase(vendeur_client, [(stylo, 4)]).json()

    cancelled = vendeur_client.post(f"{SALES}{sale['id']}/cancel/")

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["invoice"]["status"] == "cancelled"
    stylo.refresh_from_db()
    assert stylo.current_stock == 50
    assert vendeur_client.post(f"{SALES}{sale['id']}/cancel/").status_code == 409


@pytest.mark.django_db
def test_sale_with_payment_cannot_be_cancelled(vendeur_client, stylo, cash):
    sale = purchase(vendeur_client, [(stylo, 4)]).json()
    vendeur_client.post(
        "/api/sales/payments/",
        {"invoice": sale["invoice"]["id"], "payment_method": cash.pk, "amount": "10.00"},
        format="json",
    )

    assert vendeur_client.post(f"{SALES}{sale['id']}/cancel/").status_code == 409
    stylo.refresh_from_db()
    assert stylo.current_stock == 46


@pytest.mark.django_db
def test_company_tax_rate_is_applied_to_the_invoice(vendeur_client, stylo):
    from settings_app.models import CompanyProfile

    profile = CompanyProfile.get()
    profile.tax_rate = "20"
    profile.save()

    sale = purchase(vendeur_client, [(stylo, 5)]).json()

    assert sale["total_amount"] == "50.00"
    invoice = Invoice.objects.get(pk=sale["invoice"]["id"])
    assert (str(invoice.subtotal), str(invoice.tax_amount), str(invoice.total_amount)) == (
        "50.00", "10.00", "60.00",
    )


@pytest.mark.django_db
def test_list_filters_and_search(vendeur_client, stylo, customer):
    purchase(vendeur_client, [(stylo, 1)], customer=customer.pk)
    reservation(vendeur_client, [(stylo, 1)], timezone.now() + timedelta(days=1))

    assert vendeur_client.get(SALES).json()["count"] == 2
    assert vendeur_client.get(SALES, {"sale_type": "reservation"}).json()["count"] == 1
    assert vendeur_client.get(SALES, {"status": "confirmed"}).json()["count"] == 1
    assert vendeur_client.get(SALES, {"search": "Soleil"}).json()["count"] == 1


@pytest.mark.django_db
def test_sales_cannot_be_edited_or_deleted(api_client, create_user, vendeur_client, stylo):
    sale = purchase(vendeur_client, [(stylo, 1)]).json()
    api_client.force_authenticate(create_user("awa", role="Admin"))

    assert api_client.patch(f"{SALES}{sale['id']}/", {}, format="json").status_code == 405
    assert api_client.delete(f"{SALES}{sale['id']}/").status_code == 405


@pytest.mark.django_db
def test_module_permissions(api_client, create_user, stylo):
    api_client.force_authenticate(create_user("marc", role="Magasinier"))  # pas d'accès aux ventes
    assert api_client.get(SALES).status_code == 403
    assert purchase(api_client, [(stylo, 1)]).status_code == 403

    api_client.force_authenticate(None)
    assert api_client.get(SALES).status_code == 401
