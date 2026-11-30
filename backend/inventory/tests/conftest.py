import datetime

import pytest

from inventory.models import Article, Supplier


@pytest.fixture
def magasinier_client(api_client, create_user):
    """Client connecté en Magasinier : lecture + écriture sur inventory."""
    api_client.force_authenticate(create_user("marc", role="Magasinier"))
    return api_client


@pytest.fixture
def supplier(db):
    return Supplier.objects.create(name="Distri Plus")


@pytest.fixture
def stylo(db):
    return Article.objects.create(
        sku="STY-001", name="Stylo bleu", purchase_price="1.50",
        sale_price="2.50", alert_threshold=5,
    )


@pytest.fixture
def cahier(db):
    return Article.objects.create(
        sku="CAH-001", name="Cahier A4", purchase_price="3.00",
        sale_price="4.50", alert_threshold=10,
    )


@pytest.fixture
def today():
    return datetime.date(2026, 11, 17)
