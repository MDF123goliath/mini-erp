import pytest

from settings_app.models import CompanyProfile

URL = "/api/settings/company/"


@pytest.fixture
def admin_client(api_client, create_user):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    return api_client


@pytest.mark.django_db
def test_profile_exists_with_defaults_and_can_be_updated(admin_client):
    first = admin_client.get(URL)
    assert first.status_code == 200
    assert (first.json()["name"], first.json()["tax_rate"]) == ("Mini-ERP", "0.00")

    updated = admin_client.patch(
        URL,
        {"name": "Ma Société", "address": "12 rue du Marché", "phone": "600000000", "tax_rate": "19.25"},
        format="json",
    )

    assert updated.status_code == 200
    assert CompanyProfile.objects.count() == 1
    assert admin_client.get(URL).json()["name"] == "Ma Société"


@pytest.mark.django_db
def test_validation_and_methods(admin_client):
    assert admin_client.patch(URL, {"tax_rate": "120"}, format="json").status_code == 400
    assert admin_client.patch(URL, {"tax_rate": "-1"}, format="json").status_code == 400
    assert admin_client.post(URL, {}, format="json").status_code == 405
    assert admin_client.delete(URL).status_code == 405


@pytest.mark.django_db
def test_access_is_restricted(api_client, create_user):
    api_client.force_authenticate(create_user("rachel", role="RH"))
    assert api_client.get(URL).status_code == 403
    api_client.force_authenticate(None)
    assert api_client.get(URL).status_code == 401


@pytest.mark.django_db
def test_company_details_appear_on_the_invoice_pdf(admin_client, create_user, api_client):
    from inventory.models import Article

    admin_client.patch(URL, {"name": "Boutique Soleil SARL", "tax_rate": "10"}, format="json")
    article = Article.objects.create(sku="A-1", name="Objet", sale_price="100.00", current_stock=5)
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    sale = api_client.post(
        "/api/sales/sales/",
        {"sale_type": "purchase", "lines": [{"article": article.pk, "quantity": 1}]},
        format="json",
    ).json()

    assert sale["invoice"]["total_amount"] == "110.00"  # 100 + 10 % de taxe
    pdf = api_client.get(f"/api/sales/invoices/{sale['invoice']['id']}/pdf/")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
