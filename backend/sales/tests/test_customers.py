import pytest

from sales.models import Sale
from sales.tests.conftest import purchase

URL = "/api/sales/customers/"


@pytest.mark.django_db
def test_vendeur_manages_customers_but_cannot_delete(vendeur_client):
    created = vendeur_client.post(URL, {"name": "Chez Paul", "phone": "600000000"}, format="json")
    assert created.status_code == 201
    pk = created.json()["id"]

    assert vendeur_client.patch(f"{URL}{pk}/", {"email": "paul@example.com"}, format="json").status_code == 200
    assert vendeur_client.get(URL, {"search": "paul"}).json()["count"] == 1
    assert vendeur_client.delete(f"{URL}{pk}/").status_code == 403


@pytest.mark.django_db
def test_deleting_a_customer_keeps_their_sales(api_client, create_user, vendeur_client, stylo, customer):
    sale = purchase(vendeur_client, [(stylo, 1)], customer=customer.pk).json()
    api_client.force_authenticate(create_user("awa", role="Admin"))

    assert api_client.delete(f"{URL}{customer.pk}/").status_code == 204

    assert Sale.objects.get(pk=sale["id"]).customer is None
