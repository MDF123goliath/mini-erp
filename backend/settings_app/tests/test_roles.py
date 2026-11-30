import pytest

from authentication.models import Role, User
from authentication.services import FULL, ensure_role

ROLES = "/api/settings/roles/"


@pytest.fixture
def admin_client(api_client, create_user):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    return api_client


def matrix(**grants):
    """matrix(sales="rw", hr="r") -> liste de droits pour les cinq modules."""
    modules = ["inventory", "sales", "hr", "settings", "dashboard"]
    return [
        {
            "module": m,
            "can_read": "r" in grants.get(m, "") or "w" in grants.get(m, "") or "d" in grants.get(m, ""),
            "can_write": "w" in grants.get(m, ""),
            "can_delete": "d" in grants.get(m, ""),
        }
        for m in modules
    ]


@pytest.mark.django_db
def test_listing_shows_every_module_and_usage(admin_client, create_user):
    create_user("vanessa", role="Vendeur")

    results = {r["name"]: r for r in admin_client.get(ROLES).json()["results"]}

    assert len(results["Vendeur"]["permissions"]) == 5
    assert results["Vendeur"]["users_count"] == 1
    granted = {p["module"]: p for p in results["Vendeur"]["permissions"]}
    assert (granted["sales"]["can_write"], granted["hr"]["can_read"]) == (True, False)
    assert granted["sales"]["label"] == "Ventes"
    assert results["Admin"]["is_system"] is True and results["Vendeur"]["is_system"] is False


@pytest.mark.django_db
def test_create_role_with_permission_matrix(admin_client, api_client, create_user):
    response = admin_client.post(
        ROLES,
        {"name": "Comptable", "description": "Lit les ventes", "permissions": matrix(sales="r", dashboard="r")},
        format="json",
    )

    assert response.status_code == 201, response.json()
    granted = {p["module"]: p for p in response.json()["permissions"]}
    assert granted["sales"]["can_read"] and not granted["sales"]["can_write"]
    assert not granted["hr"]["can_read"]
    # seuls les modules lisibles sont stockés
    assert set(Role.objects.get(name="Comptable").module_permissions.values_list("module", flat=True)) == {"sales", "dashboard"}

    # un compte avec ce rôle voit exactement ces modules
    user = User.objects.create_user("comptable", "c@example.com", "S3cret-Passw0rd!", role=Role.objects.get(name="Comptable"))
    api_client.force_authenticate(user)
    assert {m["key"] for m in api_client.get("/api/auth/me/").json()["modules"]} == {"sales", "dashboard"}


@pytest.mark.django_db
def test_matrix_validation(admin_client):
    write_without_read = [{"module": "sales", "can_read": False, "can_write": True, "can_delete": False}]
    duplicate = [{"module": "sales", "can_read": True}, {"module": "sales", "can_read": True}]
    unknown = [{"module": "paie", "can_read": True}]

    for permissions in (write_without_read, duplicate, unknown):
        response = admin_client.post(ROLES, {"name": "X", "permissions": permissions}, format="json")
        assert response.status_code == 400
    assert not Role.objects.filter(name="X").exists()
    assert admin_client.post(ROLES, {"name": "Vendeur", "permissions": []}, format="json").status_code == 400


@pytest.mark.django_db
def test_update_replaces_permissions(admin_client, create_user, api_client):
    role = Role.objects.create(name="Temp")
    created = admin_client.patch(
        f"{ROLES}{role.pk}/", {"permissions": matrix(hr="rwd", dashboard="r")}, format="json"
    )
    assert created.status_code == 200

    admin_client.patch(f"{ROLES}{role.pk}/", {"permissions": matrix(sales="r")}, format="json")

    granted = {p["module"]: p for p in admin_client.get(f"{ROLES}{role.pk}/").json()["permissions"]}
    assert [m for m, p in granted.items() if p["can_read"]] == ["sales"]

    renamed = admin_client.patch(f"{ROLES}{role.pk}/", {"name": "Temp 2", "is_active": False}, format="json")
    assert renamed.json()["name"] == "Temp 2" and renamed.json()["is_active"] is False


@pytest.mark.django_db
def test_admin_role_is_protected(admin_client):
    admin = Role.objects.get(name="Admin")

    assert admin_client.patch(f"{ROLES}{admin.pk}/", {"is_active": False}, format="json").status_code == 409
    assert admin_client.patch(f"{ROLES}{admin.pk}/", {"permissions": matrix()}, format="json").status_code == 409
    assert admin_client.delete(f"{ROLES}{admin.pk}/").status_code == 409
    admin.refresh_from_db()
    assert admin.is_active and admin.module_permissions.count() == 5


@pytest.mark.django_db
def test_role_in_use_cannot_be_deleted_but_unused_can(admin_client, create_user):
    create_user("vanessa", role="Vendeur")
    used = Role.objects.get(name="Vendeur")
    unused = Role.objects.create(name="Stagiaire")

    assert admin_client.delete(f"{ROLES}{used.pk}/").status_code == 409
    assert admin_client.delete(f"{ROLES}{unused.pk}/").status_code == 204


@pytest.mark.django_db
def test_only_configuration_roles_manage_roles(api_client, create_user):
    api_client.force_authenticate(create_user("rachel", role="RH"))
    assert api_client.get(ROLES).status_code == 403
    assert api_client.post(ROLES, {"name": "Pirate", "permissions": matrix(settings="rwd")}, format="json").status_code == 403


@pytest.mark.django_db
def test_user_protections_against_lockout(api_client, create_user, roles):
    sole_admin = create_user("awa", role="Admin")
    manager_role = ensure_role("Gestionnaire", "Gère la configuration", {"settings": FULL})
    manager = User.objects.create_user("manu", "manu@example.com", "S3cret-Passw0rd!", role=manager_role)
    users = "/api/auth/users/"

    # on ne se désactive pas soi-même et on ne change pas son propre rôle
    api_client.force_authenticate(manager)
    assert api_client.patch(f"{users}{manager.pk}/", {"is_active": False}, format="json").status_code == 400
    assert api_client.patch(f"{users}{manager.pk}/", {"role": roles["Vendeur"].pk}, format="json").status_code == 400

    # le dernier administrateur ne peut être ni désactivé ni rétrogradé
    blocked = api_client.patch(f"{users}{sole_admin.pk}/", {"is_active": False}, format="json")
    assert blocked.status_code == 400
    assert api_client.patch(f"{users}{sole_admin.pk}/", {"role": roles["Vendeur"].pk}, format="json").status_code == 400

    # avec un second administrateur, c'est possible
    second = create_user("bob", role="Admin")
    assert api_client.patch(f"{users}{sole_admin.pk}/", {"is_active": False}, format="json").status_code == 200
    assert api_client.patch(f"{users}{second.pk}/", {"is_active": False}, format="json").status_code == 400
