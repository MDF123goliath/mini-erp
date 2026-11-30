import re

import pytest

from inventory.models import Delivery, StockMovement, Supplier

URL = "/api/inventory/deliveries/"


def payload(supplier, today, lines, **extra):
    return {
        "supplier": supplier.pk,
        "delivery_date": today.isoformat(),
        "lines": [
            {"article": article.pk, "quantity": qty, **({"unit_cost": cost} if cost else {})}
            for article, qty, cost in lines
        ],
        **extra,
    }


@pytest.fixture
def delivery(magasinier_client, supplier, stylo, cahier, today):
    response = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 100, "1.20"), (cahier, 20, None)]),
        format="json",
    )
    assert response.status_code == 201, response.json()
    return response.json()


@pytest.mark.django_db
def test_create_delivery_generates_reference_and_totals(delivery, stylo, cahier):
    assert re.fullmatch(r"LIV-2026-\d{6}", delivery["reference"])
    assert delivery["status"] == "pending"
    # 100 x 1,20 + 20 x 3,00 (prix d'achat de l'article, car aucun coût fourni)
    assert delivery["total_cost"] == "180.00"
    costs = {line["article_sku"]: line["unit_cost"] for line in delivery["lines"]}
    assert costs == {"STY-001": "1.20", "CAH-001": "3.00"}
    stylo.refresh_from_db()
    assert stylo.current_stock == 0  # rien n'entre en stock avant la réception


@pytest.mark.django_db
def test_delivery_validation(magasinier_client, supplier, stylo, today):
    empty = magasinier_client.post(URL, payload(supplier, today, []), format="json")
    duplicate = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 1, None), (stylo, 2, None)]), format="json"
    )
    zero = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 0, None)]), format="json"
    )

    assert empty.status_code == duplicate.status_code == zero.status_code == 400


@pytest.mark.django_db
def test_inactive_supplier_or_article_is_rejected(magasinier_client, supplier, stylo, today):
    Supplier.objects.filter(pk=supplier.pk).update(is_active=False)
    inactive_supplier = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 1, None)]), format="json"
    )
    assert inactive_supplier.status_code == 400

    Supplier.objects.filter(pk=supplier.pk).update(is_active=True)
    stylo.is_active = False
    stylo.save()
    inactive_article = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 1, None)]), format="json"
    )
    assert inactive_article.status_code == 400


@pytest.mark.django_db
def test_receive_updates_stock_and_writes_movements(
    magasinier_client, delivery, stylo, cahier
):
    response = magasinier_client.post(f"{URL}{delivery['id']}/receive/")

    assert response.status_code == 200
    assert response.json()["status"] == "received"
    assert response.json()["received_by_name"]
    stylo.refresh_from_db()
    cahier.refresh_from_db()
    assert (stylo.current_stock, cahier.current_stock) == (100, 20)

    movements = StockMovement.objects.filter(movement_type="in_delivery")
    assert movements.count() == 2
    assert all(m.delivery_line_id for m in movements)
    assert {m.note for m in movements} == {f"Livraison {delivery['reference']}"}


@pytest.mark.django_db
def test_receiving_twice_is_refused_and_stock_unchanged(magasinier_client, delivery, stylo):
    magasinier_client.post(f"{URL}{delivery['id']}/receive/")

    again = magasinier_client.post(f"{URL}{delivery['id']}/receive/")

    assert again.status_code == 409
    stylo.refresh_from_db()
    assert stylo.current_stock == 100


@pytest.mark.django_db
def test_cancel_pending_delivery(magasinier_client, delivery, stylo):
    cancelled = magasinier_client.post(f"{URL}{delivery['id']}/cancel/")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    assert magasinier_client.post(f"{URL}{delivery['id']}/receive/").status_code == 409
    stylo.refresh_from_db()
    assert stylo.current_stock == 0


@pytest.mark.django_db
def test_received_delivery_cannot_be_cancelled(magasinier_client, delivery):
    magasinier_client.post(f"{URL}{delivery['id']}/receive/")
    assert magasinier_client.post(f"{URL}{delivery['id']}/cancel/").status_code == 409


@pytest.mark.django_db
def test_pending_delivery_can_be_edited_but_not_after_reception(
    magasinier_client, delivery, supplier, cahier
):
    edited = magasinier_client.patch(
        f"{URL}{delivery['id']}/",
        {"note": "Urgent", "lines": [{"article": cahier.pk, "quantity": 5}]},
        format="json",
    )
    assert edited.status_code == 200
    assert edited.json()["note"] == "Urgent"
    assert [l["article_sku"] for l in edited.json()["lines"]] == ["CAH-001"]
    assert edited.json()["total_cost"] == "15.00"

    magasinier_client.post(f"{URL}{delivery['id']}/receive/")
    locked = magasinier_client.patch(f"{URL}{delivery['id']}/", {"note": "x"}, format="json")
    assert locked.status_code == 409


@pytest.mark.django_db
def test_filter_by_status(magasinier_client, delivery):
    magasinier_client.post(f"{URL}{delivery['id']}/receive/")

    received = magasinier_client.get(URL, {"status": "received"}).json()
    pending = magasinier_client.get(URL, {"status": "pending"}).json()

    assert (received["count"], pending["count"]) == (1, 0)


@pytest.mark.django_db
def test_deliveries_cannot_be_deleted_even_by_admin(api_client, create_user, delivery):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    assert api_client.delete(f"{URL}{delivery['id']}/").status_code == 405


@pytest.mark.django_db
def test_vendeur_cannot_receive(api_client, create_user, delivery):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.post(f"{URL}{delivery['id']}/receive/").status_code == 403


@pytest.mark.django_db
def test_supplier_with_deliveries_cannot_be_deleted(api_client, create_user, delivery, supplier):
    api_client.force_authenticate(create_user("awa", role="Admin"))

    response = api_client.delete(f"/api/inventory/suppliers/{supplier.pk}/")

    assert response.status_code == 409
    assert Delivery.objects.count() == 1


@pytest.mark.django_db
def test_article_used_in_a_delivery_cannot_be_deleted(api_client, create_user, delivery, stylo):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    assert api_client.delete(f"/api/inventory/articles/{stylo.pk}/").status_code == 409
