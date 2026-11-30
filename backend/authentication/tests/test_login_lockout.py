import pytest

@pytest.mark.django_db
def test_admin_can_list_and_unlock_blocked_ip(api_client, create_user, password):
    create_user("alice")
    for _ in range(3):
        api_client.post(
            "/api/auth/login/",
            {"username": "alice", "password": "faux"},
            format="json",
            REMOTE_ADDR="10.0.0.42",
        )

    # Un vendeur n'a pas accès au module Configuration
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get("/api/auth/login-attempts/").status_code == 403

    # L'administrateur voit l'IP bloquée et peut la débloquer
    api_client.force_authenticate(create_user("awa", role="Admin"))
    listing = api_client.get("/api/auth/login-attempts/", {"locked": "true"}).json()
    assert listing["count"] == 1
    attempt = listing["results"][0]
    assert attempt["ip_address"] == "10.0.0.42"
    assert attempt["is_locked"] is True

    unlock = api_client.post(f"/api/auth/login-attempts/{attempt['id']}/unlock/")
    assert unlock.status_code == 204

    # L'IP 10.0.0.42 peut immédiatement se reconnecter
    api_client.force_authenticate(None)
    ok = api_client.post(
        "/api/auth/login/",
        {"username": "alice", "password": password},
        format="json",
        REMOTE_ADDR="10.0.0.42",
    )
    assert ok.status_code == 200