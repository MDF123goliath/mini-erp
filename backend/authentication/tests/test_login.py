import jwt
import pytest
from django.conf import settings

from authentication.models import User

LOGIN_URL = "/api/auth/login/"


def login(client, username, password):
    return client.post(
        LOGIN_URL, {"username": username, "password": password}, format="json"
    )


@pytest.mark.django_db
def test_login_success_returns_tokens_profile_and_modules(
    api_client, create_user, password
):
    create_user("alice", role="Vendeur")

    response = login(api_client, "alice", password)

    assert response.status_code == 200
    body = response.json()
    assert {"access", "refresh", "user"} <= body.keys()
    assert body["user"]["username"] == "alice"
    assert body["user"]["role"]["name"] == "Vendeur"
    keys = {m["key"] for m in body["user"]["modules"]}
    assert keys == {"sales", "inventory", "dashboard"}
    sales = next(m for m in body["user"]["modules"] if m["key"] == "sales")
    assert sales["can_write"] is True and sales["can_delete"] is False


@pytest.mark.django_db
def test_login_wrong_password(api_client, create_user):
    create_user("alice")
    assert login(api_client, "alice", "mauvais").status_code == 401


@pytest.mark.django_db
def test_login_unknown_user(api_client):
    assert login(api_client, "inconnu", "x").status_code == 401


@pytest.mark.django_db
def test_login_inactive_user(api_client, create_user, password):
    create_user("alice", is_active=False)
    assert login(api_client, "alice", password).status_code == 401


@pytest.mark.django_db
def test_login_refused_when_role_is_disabled(api_client, create_user, password, roles):
    create_user("alice", role="Vendeur")
    roles["Vendeur"].is_active = False
    roles["Vendeur"].save()
    assert login(api_client, "alice", password).status_code == 401


@pytest.mark.django_db
def test_login_refused_without_role(api_client, create_user, password):
    create_user("alice", role=None)
    assert login(api_client, "alice", password).status_code == 401


@pytest.mark.django_db
def test_superuser_gets_admin_role_and_all_modules(api_client, password):
    User.objects.create_superuser("root", "root@example.com", password)

    body = login(api_client, "root", password).json()

    assert body["user"]["role"]["name"] == "Admin"
    assert len(body["user"]["modules"]) == 5


@pytest.mark.django_db
def test_access_token_lifetime_is_12_hours(api_client, create_user, password):
    create_user("alice")
    access = login(api_client, "alice", password).json()["access"]

    claims = jwt.decode(access, options={"verify_signature": False})

    assert claims["exp"] - claims["iat"] == 12 * 3600
    assert claims["role"] == "Vendeur"
    assert settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds() == 12 * 3600
