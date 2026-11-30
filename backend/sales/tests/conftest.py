import pytest

from inventory.models import Article
from sales.models import Customer, PaymentMethod


@pytest.fixture
def vendeur(create_user):
    return create_user("vanessa", role="Vendeur")


@pytest.fixture
def vendeur_client(api_client, vendeur):
    api_client.force_authenticate(vendeur)
    return api_client


@pytest.fixture
def stylo(db):
    return Article.objects.create(
        sku="STY-001", name="Stylo bleu", sale_price="10.00", current_stock=50
    )


@pytest.fixture
def cahier(db):
    return Article.objects.create(
        sku="CAH-001", name="Cahier A4", sale_price="25.00", current_stock=5
    )


@pytest.fixture
def customer(db):
    return Customer.objects.create(name="Boutique Soleil")


@pytest.fixture
def cash(db):
    return PaymentMethod.objects.get(name="Espèces")


def purchase(client, lines, **extra):
    """Crée un achat. lines : [(article, quantité), ...]"""
    return client.post(
        "/api/sales/sales/",
        {
            "sale_type": "purchase",
            "lines": [{"article": a.pk, "quantity": q} for a, q in lines],
            **extra,
        },
        format="json",
    )


def reservation(client, lines, expiry, **extra):
    return client.post(
        "/api/sales/sales/",
        {
            "sale_type": "reservation",
            "reservation_expiry": expiry.isoformat(),
            "lines": [{"article": a.pk, "quantity": q} for a, q in lines],
            **extra,
        },
        format="json",
    )
