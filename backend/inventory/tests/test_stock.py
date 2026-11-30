import pytest

from inventory.models import StockMovement


def adjust(client, article, quantity, note=""):
    return client.post(
        f"/api/inventory/articles/{article.pk}/adjust-stock/",
        {"quantity": quantity, "note": note},
        format="json",
    )


@pytest.mark.django_db
def test_adjust_stock_up_and_down_writes_movements(magasinier_client, stylo):
    assert adjust(magasinier_client, stylo, 20, "Inventaire").json()["current_stock"] == 20
    assert adjust(magasinier_client, stylo, -5, "Casse").json()["current_stock"] == 15

    movements = list(StockMovement.objects.filter(article=stylo).order_by("id"))
    assert [(m.quantity, m.stock_after) for m in movements] == [(20, 20), (-5, 15)]
    assert movements[0].movement_type == "adjustment"
    assert movements[0].created_by.username == "marc"


@pytest.mark.django_db
def test_adjustment_cannot_make_stock_negative(magasinier_client, stylo):
    adjust(magasinier_client, stylo, 3)

    response = adjust(magasinier_client, stylo, -4)

    assert response.status_code == 400
    assert "quantity" in response.json()
    stylo.refresh_from_db()
    assert stylo.current_stock == 3
    assert StockMovement.objects.filter(article=stylo).count() == 1


@pytest.mark.django_db
def test_zero_adjustment_is_rejected(magasinier_client, stylo):
    assert adjust(magasinier_client, stylo, 0).status_code == 400


@pytest.mark.django_db
def test_vendeur_cannot_adjust_stock(api_client, create_user, stylo):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert adjust(api_client, stylo, 5).status_code == 403


@pytest.mark.django_db
def test_article_history_and_global_movements(magasinier_client, stylo, cahier):
    adjust(magasinier_client, stylo, 10)
    adjust(magasinier_client, stylo, -2)
    adjust(magasinier_client, cahier, 7)

    history = magasinier_client.get(f"/api/inventory/articles/{stylo.pk}/movements/").json()
    assert history["count"] == 2
    assert history["results"][0]["quantity"] == -2  # le plus récent d'abord
    assert history["results"][0]["created_by_name"]

    only_cahier = magasinier_client.get(
        "/api/inventory/stock-movements/", {"article": cahier.pk}
    ).json()
    assert only_cahier["count"] == 1
    assert only_cahier["results"][0]["movement_type_label"] == "Ajustement"


@pytest.mark.django_db
def test_movements_are_read_only(magasinier_client):
    response = magasinier_client.post("/api/inventory/stock-movements/", {}, format="json")
    assert response.status_code == 405
