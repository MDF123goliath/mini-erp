import pytest
from django.db import IntegrityError, transaction

from inventory.models import Article

URL = "/api/inventory/articles/"


@pytest.mark.django_db
def test_vendeur_can_read_but_not_write(api_client, create_user, stylo):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))

    assert api_client.get(URL).status_code == 200
    created = api_client.post(URL, {"sku": "X", "name": "X"}, format="json")
    assert created.status_code == 403


@pytest.mark.django_db
def test_role_without_inventory_access_is_forbidden(api_client, create_user):
    api_client.force_authenticate(create_user("rachel", role="RH"))
    assert api_client.get(URL).status_code == 403


@pytest.mark.django_db
def test_anonymous_is_rejected(api_client):
    assert api_client.get(URL).status_code == 401


@pytest.mark.django_db
def test_create_article_ignores_client_supplied_stock(magasinier_client):
    response = magasinier_client.post(
        URL,
        {
            "sku": " sty-9 ",
            "name": "Stylo noir",
            "purchase_price": "1.50",
            "sale_price": "2.00",
            "alert_threshold": 5,
            "current_stock": 50,
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["sku"] == "STY-9"
    assert response.json()["current_stock"] == 0
    assert Article.objects.get(sku="STY-9").current_stock == 0


@pytest.mark.django_db
def test_duplicate_sku_and_negative_price_are_rejected(magasinier_client, stylo):
    duplicate = magasinier_client.post(
        URL, {"sku": "STY-001", "name": "Autre"}, format="json"
    )
    negative = magasinier_client.post(
        URL, {"sku": "NEW-1", "name": "Autre", "sale_price": "-1"}, format="json"
    )

    assert duplicate.status_code == 400
    assert negative.status_code == 400


@pytest.mark.django_db
def test_search_and_low_stock_filter(magasinier_client, stylo, cahier):
    Article.objects.filter(pk=stylo.pk).update(current_stock=3)  # sous le seuil (5)
    Article.objects.filter(pk=cahier.pk).update(current_stock=40)

    found = magasinier_client.get(URL, {"search": "cahier"}).json()
    low = magasinier_client.get(URL, {"low_stock": "true"}).json()
    ok = magasinier_client.get(URL, {"low_stock": "false"}).json()

    assert [a["sku"] for a in found["results"]] == ["CAH-001"]
    assert [a["sku"] for a in low["results"]] == ["STY-001"]
    assert low["results"][0]["is_low_stock"] is True
    assert [a["sku"] for a in ok["results"]] == ["CAH-001"]


@pytest.mark.django_db
def test_page_size_can_be_raised_for_dropdowns(magasinier_client):
    for i in range(25):
        Article.objects.create(sku=f"A-{i:02d}", name=f"Article {i}")

    assert len(magasinier_client.get(URL).json()["results"]) == 20
    big = magasinier_client.get(URL, {"page_size": 100}).json()
    assert len(big["results"]) == 25


@pytest.mark.django_db
def test_stock_can_never_be_negative_in_database(stylo):
    with pytest.raises(IntegrityError), transaction.atomic():
        Article.objects.filter(pk=stylo.pk).update(current_stock=-1)


@pytest.mark.django_db
def test_magasinier_cannot_delete_but_admin_can(api_client, create_user, stylo):
    api_client.force_authenticate(create_user("marc", role="Magasinier"))
    assert api_client.delete(f"{URL}{stylo.pk}/").status_code == 403

    api_client.force_authenticate(create_user("awa", role="Admin"))
    assert api_client.delete(f"{URL}{stylo.pk}/").status_code == 204
