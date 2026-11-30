import pytest

from sales.models import PaymentMethod, Sale
from sales.tests.conftest import purchase

PAYMENTS = "/api/sales/payments/"


def pay(client, invoice_id, method, amount, **extra):
    return client.post(
        PAYMENTS,
        {"invoice": invoice_id, "payment_method": method.pk, "amount": amount, **extra},
        format="json",
    )


@pytest.fixture
def sale(vendeur_client, stylo):
    return purchase(vendeur_client, [(stylo, 10)]).json()  # facture de 100.00


@pytest.mark.django_db
def test_default_payment_methods_exist():
    names = set(PaymentMethod.objects.values_list("name", flat=True))
    assert {"Espèces", "Mobile money", "Carte bancaire", "Virement"} <= names


@pytest.mark.django_db
def test_partial_then_full_payment_marks_invoice_and_sale_paid(vendeur_client, sale, cash):
    invoice_id = sale["invoice"]["id"]

    first = pay(vendeur_client, invoice_id, cash, "40.00", transaction_ref="RECU-1")
    assert first.status_code == 201, first.json()
    assert first.json()["payment_method_name"] == "Espèces"

    invoice = vendeur_client.get(f"/api/sales/invoices/{invoice_id}/").json()
    assert (invoice["status"], invoice["amount_paid"], invoice["balance"]) == ("issued", "40.00", "60.00")
    assert Sale.objects.get(pk=sale["id"]).status == "confirmed"

    assert pay(vendeur_client, invoice_id, cash, "60.00").status_code == 201

    invoice = vendeur_client.get(f"/api/sales/invoices/{invoice_id}/").json()
    assert (invoice["status"], invoice["balance"]) == ("paid", "0.00")
    assert len(invoice["payments"]) == 2
    assert Sale.objects.get(pk=sale["id"]).status == "paid"


@pytest.mark.django_db
def test_payment_cannot_exceed_balance(vendeur_client, sale, cash):
    response = pay(vendeur_client, sale["invoice"]["id"], cash, "100.01")

    assert response.status_code == 400
    assert "amount" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize("amount", ["0", "-5"])
def test_payment_amount_must_be_positive(vendeur_client, sale, cash, amount):
    assert pay(vendeur_client, sale["invoice"]["id"], cash, amount).status_code == 400


@pytest.mark.django_db
def test_no_payment_on_paid_or_cancelled_invoice(vendeur_client, stylo, cash):
    paid = purchase(vendeur_client, [(stylo, 1)]).json()
    pay(vendeur_client, paid["invoice"]["id"], cash, "10.00")
    assert pay(vendeur_client, paid["invoice"]["id"], cash, "1.00").status_code == 409

    cancelled = purchase(vendeur_client, [(stylo, 1)]).json()
    vendeur_client.post(f"/api/sales/sales/{cancelled['id']}/cancel/")
    assert pay(vendeur_client, cancelled["invoice"]["id"], cash, "1.00").status_code == 409


@pytest.mark.django_db
def test_inactive_payment_method_is_rejected(vendeur_client, sale, cash):
    cash.is_active = False
    cash.save()
    assert pay(vendeur_client, sale["invoice"]["id"], cash, "10.00").status_code == 400


@pytest.mark.django_db
def test_payments_are_immutable(api_client, create_user, vendeur_client, sale, cash):
    payment = pay(vendeur_client, sale["invoice"]["id"], cash, "10.00").json()
    api_client.force_authenticate(create_user("awa", role="Admin"))

    assert api_client.patch(f"{PAYMENTS}{payment['id']}/", {}, format="json").status_code == 405
    assert api_client.delete(f"{PAYMENTS}{payment['id']}/").status_code == 405


@pytest.mark.django_db
def test_invoice_list_and_filters(vendeur_client, sale, stylo, cash):
    other = purchase(vendeur_client, [(stylo, 1)]).json()
    pay(vendeur_client, other["invoice"]["id"], cash, "10.00")

    listing = vendeur_client.get("/api/sales/invoices/").json()
    paid = vendeur_client.get("/api/sales/invoices/", {"status": "paid"}).json()
    found = vendeur_client.get("/api/sales/invoices/", {"search": sale["invoice"]["number"]}).json()

    assert listing["count"] == 2
    assert paid["count"] == 1
    assert found["count"] == 1
    assert found["results"][0]["sale_reference"] == sale["reference"]


@pytest.mark.django_db
def test_invoice_pdf(vendeur_client, sale, cash, customer=None):
    pay(vendeur_client, sale["invoice"]["id"], cash, "30.00")

    response = vendeur_client.get(f"/api/sales/invoices/{sale['invoice']['id']}/pdf/")

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert sale["invoice"]["number"] in response["Content-Disposition"]
    assert response.content.startswith(b"%PDF")


@pytest.mark.django_db
def test_invoice_pdf_requires_sales_access(api_client, create_user, sale):
    api_client.force_authenticate(create_user("marc", role="Magasinier"))
    assert api_client.get(f"/api/sales/invoices/{sale['invoice']['id']}/pdf/").status_code == 403
