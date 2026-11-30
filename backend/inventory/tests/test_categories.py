import pytest

from inventory.models import Article, Category

URL = "/api/inventory/categories/"


@pytest.mark.django_db
def test_category_hierarchy_and_self_parent_rejected(magasinier_client):
    parent = magasinier_client.post(URL, {"name": "Papeterie"}, format="json").json()
    child = magasinier_client.post(
        URL, {"name": "Stylos", "parent": parent["id"]}, format="json"
    ).json()
    assert child["parent_name"] == "Papeterie"

    loop = magasinier_client.patch(
        f"{URL}{parent['id']}/", {"parent": parent["id"]}, format="json"
    )
    assert loop.status_code == 400


@pytest.mark.django_db
def test_deleting_a_category_keeps_its_articles(api_client, create_user):
    category = Category.objects.create(name="Divers")
    article = Article.objects.create(sku="D-1", name="Objet", category=category)
    api_client.force_authenticate(create_user("awa", role="Admin"))

    assert api_client.delete(f"{URL}{category.pk}/").status_code == 204

    article.refresh_from_db()
    assert article.category is None
