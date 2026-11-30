from datetime import timedelta

import pytest
from django.utils import timezone

from authentication.models import LoginAttempt

LOGIN_URL = "/api/auth/login/"
STATUS_URL = "/api/auth/login-status/"


@pytest.mark.django_db
def test_ip_is_locked_after_three_failed_logins(api_client, create_user, password):
    create_user("alice")

    # 1er et 2e échecs -> 401 avec décompte serveur
    r1 = api_client.post(LOGIN_URL, {"username": "alice", "password": "faux"}, format="json")
    assert r1.status_code == 401
    assert r1.json()["attempts_left"] == 2

    r2 = api_client.post(LOGIN_URL, {"username": "alice", "password": "faux"}, format="json")
    assert r2.status_code == 401
    assert r2.json()["attempts_left"] == 1

    # 3e échec -> 429 + blocage 15 min
    r3 = api_client.post(LOGIN_URL, {"username": "alice", "password": "faux"}, format="json")
    assert r3.status_code == 429
    assert r3.json()["locked"] is True
    assert r3.json()["retry_after"] > 0

    # Même avec le bon mot de passe, l'IP reste bloquée
    blocked = api_client.post(LOGIN_URL, {"username": "alice", "password": password}, format="json")
    assert blocked.status_code == 429

    # L'endpoint de statut confirme le blocage (même si le cache navigateur est vidé)
    status_resp = api_client.get(STATUS_URL)
    assert status_resp.status_code == 200
    assert status_resp.json()["locked"] is True


@pytest.mark.django_db
def test_different_ip_is_not_affected(api_client, create_user, password):
    create_user("alice")

    for _ in range(3):
        api_client.post(
            LOGIN_URL,
            {"username": "alice", "password": "faux"},
            format="json",
            REMOTE_ADDR="10.0.0.1",
        )

    ok = api_client.post(
        LOGIN_URL,
        {"username": "alice", "password": password},
        format="json",
        REMOTE_ADDR="10.0.0.2",
    )
    assert ok.status_code == 200


@pytest.mark.django_db
def test_successful_login_and_expiry_reset_attempts(api_client, create_user, password):
    create_user("alice")

    assert api_client.post(LOGIN_URL, {"username": "alice", "password": "faux"}, format="json").status_code == 401
    assert api_client.post(LOGIN_URL, {"username": "alice", "password": password}, format="json").status_code == 200
    assert not LoginAttempt.objects.exists()

    for _ in range(3):
        api_client.post(LOGIN_URL, {"username": "alice", "password": "faux"}, format="json")
    LoginAttempt.objects.update(locked_until=timezone.now() - timedelta(seconds=1))

    assert api_client.get(STATUS_URL).json()["locked"] is False
    assert api_client.post(LOGIN_URL, {"username": "alice", "password": password}, format="json").status_code == 200