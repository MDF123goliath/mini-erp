import pytest

from authentication.tests.test_login import login


def bearer(client, token):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")


@pytest.mark.django_db
def test_me_requires_authentication(api_client):
    assert api_client.get("/api/auth/me/").status_code == 401


@pytest.mark.django_db
def test_me_returns_current_user(api_client, create_user, password):
    create_user("alice", role="RH")
    tokens = login(api_client, "alice", password).json()

    bearer(api_client, tokens["access"])
    response = api_client.get("/api/auth/me/")

    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert {m["key"] for m in response.json()["modules"]} == {"hr", "dashboard"}


@pytest.mark.django_db
def test_refresh_rotates_the_refresh_token(api_client, create_user, password):
    create_user("alice")
    tokens = login(api_client, "alice", password).json()

    response = api_client.post(
        "/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json"
    )
    assert response.status_code == 200
    assert response.json()["access"]
    assert response.json()["refresh"] != tokens["refresh"]

    # L'ancien jeton de rafraîchissement ne peut plus servir.
    reuse = api_client.post(
        "/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json"
    )
    assert reuse.status_code == 401


@pytest.mark.django_db
def test_logout_blacklists_refresh_token(api_client, create_user, password):
    create_user("alice")
    tokens = login(api_client, "alice", password).json()
    bearer(api_client, tokens["access"])

    response = api_client.post(
        "/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json"
    )
    assert response.status_code == 204

    api_client.credentials()
    refresh = api_client.post(
        "/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json"
    )
    assert refresh.status_code == 401


@pytest.mark.django_db
def test_logout_rejects_someone_elses_token(api_client, create_user, password):
    create_user("alice")
    create_user("bob")
    alice = login(api_client, "alice", password).json()
    bob = login(api_client, "bob", password).json()

    bearer(api_client, bob["access"])
    response = api_client.post(
        "/api/auth/logout/", {"refresh": alice["refresh"]}, format="json"
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_change_password_revokes_existing_sessions(api_client, create_user, password):
    create_user("alice")
    tokens = login(api_client, "alice", password).json()
    bearer(api_client, tokens["access"])

    wrong = api_client.post(
        "/api/auth/change-password/",
        {"old_password": "faux", "new_password": "N0uveau-Mot-de-passe!"},
        format="json",
    )
    assert wrong.status_code == 400

    ok = api_client.post(
        "/api/auth/change-password/",
        {"old_password": password, "new_password": "N0uveau-Mot-de-passe!"},
        format="json",
    )
    assert ok.status_code == 200

    api_client.credentials()
    assert login(api_client, "alice", password).status_code == 401
    assert login(api_client, "alice", "N0uveau-Mot-de-passe!").status_code == 200
    old_refresh = api_client.post(
        "/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json"
    )
    assert old_refresh.status_code == 401


@pytest.mark.django_db
def test_change_password_rejects_weak_password(api_client, create_user, password):
    create_user("alice")
    tokens = login(api_client, "alice", password).json()
    bearer(api_client, tokens["access"])

    response = api_client.post(
        "/api/auth/change-password/",
        {"old_password": password, "new_password": "123"},
        format="json",
    )

    assert response.status_code == 400
    assert "new_password" in response.json()
