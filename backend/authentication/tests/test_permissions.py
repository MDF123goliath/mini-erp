import pytest


@pytest.mark.django_db
def test_module_permissions_follow_the_role(create_user):
    magasinier = create_user("marc", role="Magasinier")

    assert magasinier.has_module_permission("inventory", "write")
    assert not magasinier.has_module_permission("inventory", "delete")
    assert magasinier.has_module_permission("dashboard", "read")
    assert not magasinier.has_module_permission("dashboard", "write")
    assert not magasinier.has_module_permission("sales", "read")
    assert not magasinier.has_module_permission("settings", "read")


@pytest.mark.django_db
def test_users_endpoint_is_forbidden_without_settings_access(api_client, create_user):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get("/api/auth/users/").status_code == 403


@pytest.mark.django_db
def test_users_endpoint_requires_authentication(api_client):
    assert api_client.get("/api/auth/users/").status_code == 401


@pytest.mark.django_db
def test_admin_can_list_create_and_update_users(api_client, create_user, roles, password):
    api_client.force_authenticate(create_user("awa", role="Admin"))

    listing = api_client.get("/api/auth/users/")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    created = api_client.post(
        "/api/auth/users/",
        {
            "username": "nouveau",
            "email": "nouveau@example.com",
            "first_name": "Nina",
            "last_name": "Neuve",
            "role": roles["Vendeur"].pk,
            "password": password,
        },
        format="json",
    )
    assert created.status_code == 201
    assert created.json()["role"]["name"] == "Vendeur"
    assert "password" not in created.json()

    user_id = created.json()["id"]
    patched = api_client.patch(
        f"/api/auth/users/{user_id}/", {"role": roles["RH"].pk}, format="json"
    )
    assert patched.status_code == 200
    assert patched.json()["role"]["name"] == "RH"

    # Le nouveau compte peut se connecter.
    api_client.force_authenticate(None)
    login = api_client.post(
        "/api/auth/login/", {"username": "nouveau", "password": password}, format="json"
    )
    assert login.status_code == 200


@pytest.mark.django_db
def test_create_user_requires_a_password(api_client, create_user, roles):
    api_client.force_authenticate(create_user("awa", role="Admin"))

    response = api_client.post(
        "/api/auth/users/",
        {"username": "x", "email": "x@example.com", "role": roles["RH"].pk},
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.json()


@pytest.mark.django_db
def test_users_cannot_be_deleted_through_the_api(api_client, create_user):
    admin = create_user("awa", role="Admin")
    api_client.force_authenticate(admin)
    assert api_client.delete(f"/api/auth/users/{admin.pk}/").status_code == 405
