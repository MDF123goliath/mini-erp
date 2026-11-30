import datetime
import re

import pytest

from audit.models import AuditLog
from inventory.models import Article, ArticleSupplier, Delivery, PurchaseOrder, StockMovement, Supplier

URL = "/api/inventory/purchase-orders/"


def payload(supplier, today, lines, **extra):
    return {
        "supplier": supplier.pk,
        "order_date": today.isoformat(),
        "lines": [
            {"article": a.pk, "quantity": q, **({"unit_cost": c} if c else {})}
            for a, q, c in lines
        ],
        **extra,
    }


@pytest.fixture
def po(magasinier_client, supplier, stylo, cahier, today):
    ArticleSupplier.objects.create(
        article=stylo, supplier=supplier, supplier_price="1.10", lead_time_days=5
    )
    response = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 50, None), (cahier, 10, "2.80")]), format="json"
    )
    assert response.status_code == 201, response.json()
    return response.json()


@pytest.mark.django_db
def test_create_po_uses_supplier_price_and_lead_time(po, stylo, today):
    assert re.fullmatch(r"CMD-2026-\d{6}", po["reference"])
    assert po["status"] == "ordered"
    assert po["expected_date"] == (today + datetime.timedelta(days=5)).isoformat()
    costs = {l["article_sku"]: l["unit_cost"] for l in po["lines"]}
    # stylo prend le tarif fournisseur (1.10), cahier le coût saisi (2.80)
    assert costs == {"STY-001": "1.10", "CAH-001": "2.80"}
    assert po["total_cost"] == "83.00"
    stylo.refresh_from_db()
    assert stylo.current_stock == 0


@pytest.mark.django_db
def test_partial_then_full_reception_creates_deliveries_and_stock(
    magasinier_client, po, stylo, cahier
):
    first = magasinier_client.post(
        f"{URL}{po['id']}/receive/",
        {"lines": [{"article": stylo.pk, "quantity": 20}]},
        format="json",
    )
    assert first.status_code == 200, first.json()
    assert first.json()["status"] == "partial"
    assert len(first.json()["deliveries"]) == 1
    stylo.refresh_from_db()
    assert stylo.current_stock == 20

    # Réception du reliquat sans préciser de lignes
    second = magasinier_client.post(f"{URL}{po['id']}/receive/", {}, format="json")
    assert second.status_code == 200
    assert second.json()["status"] == "received"
    assert len(second.json()["deliveries"]) == 2
    stylo.refresh_from_db()
    cahier.refresh_from_db()
    assert (stylo.current_stock, cahier.current_stock) == (50, 10)
    assert Delivery.objects.filter(purchase_order_id=po["id"], status="received").count() == 2
    assert StockMovement.objects.filter(movement_type="in_delivery").count() == 3


@pytest.mark.django_db
def test_cannot_receive_more_than_remaining_or_when_closed(magasinier_client, po, stylo):
    over = magasinier_client.post(
        f"{URL}{po['id']}/receive/",
        {"lines": [{"article": stylo.pk, "quantity": 51}]},
        format="json",
    )
    assert over.status_code == 400

    magasinier_client.post(f"{URL}{po['id']}/receive/", {}, format="json")
    assert magasinier_client.post(f"{URL}{po['id']}/receive/", {}, format="json").status_code == 409
    assert magasinier_client.post(f"{URL}{po['id']}/cancel/").status_code == 409
    assert magasinier_client.patch(f"{URL}{po['id']}/", {"note": "x"}, format="json").status_code == 409


@pytest.mark.django_db
def test_cancel_ordered_po_and_block_after_partial(magasinier_client, supplier, stylo, cahier, today):
    created = magasinier_client.post(
        URL, payload(supplier, today, [(stylo, 5, None)]), format="json"
    ).json()
    assert magasinier_client.post(f"{URL}{created['id']}/cancel/").json()["status"] == "cancelled"

    other = magasinier_client.post(
        URL, payload(supplier, today, [(cahier, 10, None)]), format="json"
    ).json()
    magasinier_client.post(
        f"{URL}{other['id']}/receive/",
        {"lines": [{"article": cahier.pk, "quantity": 3}]},
        format="json",
    )
    assert magasinier_client.post(f"{URL}{other['id']}/cancel/").status_code == 409


@pytest.mark.django_db
def test_po_pdf_and_permissions(api_client, create_user, magasinier_client, po):
    pdf = magasinier_client.get(f"{URL}{po['id']}/pdf/")
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert po["reference"] in pdf["Content-Disposition"]
    assert pdf.content.startswith(b"%PDF")

    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get(f"{URL}{po['id']}/pdf/").status_code == 200
    assert api_client.post(f"{URL}{po['id']}/cancel/").status_code == 403

    api_client.force_authenticate(create_user("rachel", role="RH"))
    assert api_client.get(URL).status_code == 403


# ---------------------------------------------------------------------------
# Validation à la création
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_creation_is_validated(magasinier_client, supplier, stylo, today):
    def post(lines, **extra):
        return magasinier_client.post(URL, payload(supplier, today, lines, **extra), format="json")

    assert post([]).status_code == 400  # au moins un article
    assert post([(stylo, 1, None), (stylo, 2, None)]).status_code == 400  # article en double
    assert post([(stylo, 0, None)]).status_code == 400  # quantité nulle

    early = post([(stylo, 1, None)], expected_date="2026-11-01")
    assert early.status_code == 400
    assert "expected_date" in early.json()

    Article.objects.filter(pk=stylo.pk).update(is_active=False)
    assert post([(stylo, 1, None)]).status_code == 400  # article désactivé

    Article.objects.filter(pk=stylo.pk).update(is_active=True)
    Supplier.objects.filter(pk=supplier.pk).update(is_active=False)
    assert post([(stylo, 1, None)]).status_code == 400  # fournisseur désactivé
    assert not PurchaseOrder.objects.exists()


@pytest.mark.django_db
def test_creation_records_who_created_the_order(po):
    assert PurchaseOrder.objects.get(pk=po["id"]).created_by is not None


# ---------------------------------------------------------------------------
# Modification
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_order_can_be_edited_until_something_is_received(magasinier_client, po, stylo, cahier):
    edited = magasinier_client.patch(
        f"{URL}{po['id']}/",
        {"note": "Urgent", "lines": [{"article": cahier.pk, "quantity": 4, "unit_cost": "3.10"}]},
        format="json",
    )
    assert edited.status_code == 200, edited.json()
    data = edited.json()
    assert data["reference"] == po["reference"]
    assert data["note"] == "Urgent"
    assert [(l["article_sku"], l["quantity"]) for l in data["lines"]] == [("CAH-001", 4)]
    assert data["total_cost"] == "12.40"

    magasinier_client.post(f"{URL}{po['id']}/receive/", {}, format="json")
    assert magasinier_client.patch(f"{URL}{po['id']}/", {"note": "Trop tard"}, format="json").status_code == 409


@pytest.mark.django_db
def test_partially_received_order_cannot_be_edited(magasinier_client, po, stylo):
    magasinier_client.post(
        f"{URL}{po['id']}/receive/", {"lines": [{"article": stylo.pk, "quantity": 5}]}, format="json"
    )
    assert magasinier_client.patch(f"{URL}{po['id']}/", {"note": "x"}, format="json").status_code == 409


# ---------------------------------------------------------------------------
# Réception
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_reception_lines_are_checked(magasinier_client, supplier, po, stylo, cahier, today):
    url = f"{URL}{po['id']}/receive/"
    duplicate = {"lines": [{"article": stylo.pk, "quantity": 1}, {"article": stylo.pk, "quantity": 2}]}
    assert magasinier_client.post(url, duplicate, format="json").status_code == 400

    stranger = Article.objects.create(sku="GOM-1", name="Gomme", purchase_price="1", sale_price="2")
    foreign = {"lines": [{"article": stranger.pk, "quantity": 1}]}
    assert magasinier_client.post(url, foreign, format="json").status_code == 400

    assert magasinier_client.post(url, {"lines": [{"article": stylo.pk, "quantity": 0}]}, format="json").status_code == 400
    # rien n'a été enregistré par ces tentatives
    stylo.refresh_from_db()
    assert stylo.current_stock == 0
    assert not Delivery.objects.exists()


@pytest.mark.django_db
def test_reception_records_remaining_quantities_and_linked_deliveries(magasinier_client, po, stylo):
    data = magasinier_client.post(
        f"{URL}{po['id']}/receive/",
        {"lines": [{"article": stylo.pk, "quantity": 20}], "note": "Camion du matin"},
        format="json",
    ).json()

    line = next(l for l in data["lines"] if l["article_sku"] == "STY-001")
    assert (line["quantity"], line["received_quantity"], line["remaining_quantity"]) == (50, 20, 30)
    delivery = Delivery.objects.get(purchase_order_id=po["id"])
    assert (delivery.status, delivery.note) == ("received", "Camion du matin")
    assert delivery.supplier_id == po["supplier"]


# ---------------------------------------------------------------------------
# Clôture d'une commande partiellement reçue
# ---------------------------------------------------------------------------
@pytest.fixture
def partial_po(magasinier_client, po, stylo):
    response = magasinier_client.post(
        f"{URL}{po['id']}/receive/", {"lines": [{"article": stylo.pk, "quantity": 20}]}, format="json"
    )
    assert response.json()["status"] == "partial"
    return response.json()


@pytest.mark.django_db
def test_partial_order_can_be_closed_and_keeps_the_stock_received(magasinier_client, partial_po, stylo):
    response = magasinier_client.post(f"{URL}{partial_po['id']}/close/")

    assert response.status_code == 200, response.json()
    assert response.json()["status"] == "closed"
    stylo.refresh_from_db()
    assert stylo.current_stock == 20


@pytest.mark.django_db
def test_closed_order_is_final(magasinier_client, partial_po):
    magasinier_client.post(f"{URL}{partial_po['id']}/close/")

    assert magasinier_client.post(f"{URL}{partial_po['id']}/receive/", {}, format="json").status_code == 409
    assert magasinier_client.post(f"{URL}{partial_po['id']}/cancel/").status_code == 409
    assert magasinier_client.post(f"{URL}{partial_po['id']}/close/").status_code == 409
    assert magasinier_client.patch(f"{URL}{partial_po['id']}/", {"note": "x"}, format="json").status_code == 409


@pytest.mark.django_db
def test_only_a_partial_order_can_be_closed(magasinier_client, po):
    assert magasinier_client.post(f"{URL}{po['id']}/close/").status_code == 409  # rien reçu : on annule plutôt

    magasinier_client.post(f"{URL}{po['id']}/receive/", {}, format="json")  # tout reçu
    assert magasinier_client.post(f"{URL}{po['id']}/close/").status_code == 409


@pytest.mark.django_db
def test_closing_requires_write_access(api_client, create_user, partial_po):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.post(f"{URL}{partial_po['id']}/close/").status_code == 403


# ---------------------------------------------------------------------------
# Liste et filtres
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_list_filters(magasinier_client, supplier, po, stylo, today):
    other_supplier = Supplier.objects.create(name="Papeterie Centrale")
    magasinier_client.post(URL, payload(other_supplier, today, [(stylo, 3, None)]), format="json")

    assert magasinier_client.get(URL).json()["count"] == 2
    assert magasinier_client.get(URL, {"supplier": other_supplier.pk}).json()["count"] == 1
    assert magasinier_client.get(URL, {"search": "Papeterie"}).json()["count"] == 1
    assert magasinier_client.get(URL, {"search": po["reference"]}).json()["count"] == 1
    assert magasinier_client.get(URL, {"status": "closed"}).json()["count"] == 0

    magasinier_client.post(f"{URL}{po['id']}/cancel/")
    assert magasinier_client.get(URL, {"status": "cancelled"}).json()["count"] == 1


# ---------------------------------------------------------------------------
# Journal d'audit
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_order_lifecycle_is_audited(magasinier_client, po, stylo):
    magasinier_client.post(
        f"{URL}{po['id']}/receive/", {"lines": [{"article": stylo.pk, "quantity": 20}]}, format="json"
    )
    magasinier_client.post(f"{URL}{po['id']}/close/")

    entries = AuditLog.objects.filter(model_label="inventory.purchaseorder", object_id=str(po["id"]))
    assert entries.filter(action="create").exists()
    transitions = [e.changes["status"] for e in entries.filter(action="update").order_by("id") if "status" in e.changes]
    assert transitions == [
        {"old": "ordered", "new": "partial"},
        {"old": "partial", "new": "closed"},
    ]
    assert all(e.actor_name for e in entries)

