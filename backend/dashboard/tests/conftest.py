from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from hr import services as hr_services
from inventory import services as inventory_services
from inventory.models import Article, Supplier
from sales import services as sales_services
from sales.models import Sale


def at(year, month, day):
    return timezone.make_aware(datetime(year, month, day, 12, 0))


@pytest.fixture
def seller(create_user):
    return create_user("vanessa", role="Vendeur")


@pytest.fixture
def make_article(db):
    def _make(sku, price="10.00", stock=1000, **extra):
        return Article.objects.create(sku=sku, name=f"Article {sku}", sale_price=price, current_stock=stock, **extra)
    return _make


@pytest.fixture
def make_sale(seller):
    """make_sale(date, [(article, qté), ...], status="confirmed"|"paid"|"cancelled"|"pending")"""

    def _make(when, lines, status="confirmed"):
        payload = [{"article": a, "quantity": q} for a, q in lines]
        if status == "pending":
            sale = sales_services.create_sale(
                seller=seller, sale_type="reservation", lines=payload,
                reservation_expiry=timezone.now() + timedelta(days=30),
            )
        else:
            sale = sales_services.create_sale(seller=seller, sale_type="purchase", lines=payload)
            if status == "cancelled":
                sales_services.cancel_sale(sale.pk)
        Sale.objects.filter(pk=sale.pk).update(sale_date=when)
        return sale
    return _make


@pytest.fixture
def make_delivery(seller):
    def _make(when, lines, received=True):
        supplier, _ = Supplier.objects.get_or_create(name="Distri Plus")
        delivery = inventory_services.create_delivery(
            supplier=supplier, delivery_date=when,
            lines=[{"article": a, "quantity": q, "unit_cost": cost} for a, q, cost in lines],
        )
        if received:
            inventory_services.receive_delivery(delivery.pk, seller)
        return delivery
    return _make


@pytest.fixture
def make_employee(db):
    def _make(first_name="Alice", last_name="Durand", **extra):
        extra.setdefault("hire_date", datetime(2024, 1, 1).date())
        extra.setdefault("base_salary", "100000")
        return hr_services.create_employee(first_name=first_name, last_name=last_name, **extra)
    return _make


@pytest.fixture
def admin_client(api_client, create_user):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    return api_client
