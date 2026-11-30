import datetime

import pytest
from django.utils import timezone

from audit.models import AuditLog
from authentication.models import User
from inventory.models import Article

ARTICLES = "/api/inventory/articles/"
LOGS = "/api/audit/logs/"


def article_payload(**extra):
    return {"sku": "STY-1", "name": "Stylo bleu", "purchase_price": "1.50", "sale_price": "2.50", **extra}


# ---------------------------------------------------------------------------
# Ce qui est journalisé
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_creating_through_the_api_records_who_what_and_where_from(admin_client, admin_user):
    response = admin_client.post(ARTICLES, article_payload(), format="json", REMOTE_ADDR="10.0.0.7")

    assert response.status_code == 201
    entry = AuditLog.objects.get(action="create", model_label="inventory.article")
    assert (entry.actor, entry.actor_name) == (admin_user, "Awa Ndiaye")
    assert entry.object_id == str(response.json()["id"])
    assert entry.object_repr
    assert entry.ip_address == "10.0.0.7"
    assert entry.changes["name"] == {"old": None, "new": "Stylo bleu"}
    assert entry.changes["sale_price"]["new"] == "2.50"


@pytest.mark.django_db
def test_update_keeps_only_the_fields_that_really_changed(admin_client):
    article_id = admin_client.post(ARTICLES, article_payload(), format="json").json()["id"]

    admin_client.patch(f"{ARTICLES}{article_id}/", {"sale_price": "3.00", "name": "Stylo bleu"}, format="json")

    entry = AuditLog.objects.get(action="update", object_id=str(article_id))
    assert entry.changes == {"sale_price": {"old": "2.50", "new": "3.00"}}


@pytest.mark.django_db
def test_saving_without_any_change_leaves_no_trace(admin_client):
    article_id = admin_client.post(ARTICLES, article_payload(), format="json").json()["id"]

    admin_client.patch(f"{ARTICLES}{article_id}/", {"name": "Stylo bleu"}, format="json")

    assert not AuditLog.objects.filter(action="update").exists()


@pytest.mark.django_db
def test_delete_keeps_a_copy_of_the_removed_values(admin_client):
    article_id = admin_client.post(ARTICLES, article_payload(), format="json").json()["id"]

    assert admin_client.delete(f"{ARTICLES}{article_id}/").status_code == 204

    entry = AuditLog.objects.get(action="delete", object_id=str(article_id))
    assert entry.changes["name"] == {"old": "Stylo bleu", "new": None}


@pytest.mark.django_db
def test_changes_made_outside_a_request_are_attributed_to_the_system():
    article = Article.objects.create(sku="SYS-1", name="Importé", purchase_price="1", sale_price="2")

    entry = AuditLog.objects.get(object_id=str(article.pk))
    assert (entry.actor, entry.actor_name, entry.ip_address) == (None, "Système", None)


@pytest.mark.django_db
def test_save_with_update_fields_only_records_those_fields(admin_user):
    article = Article.objects.create(sku="UF-1", name="Avant", purchase_price="1", sale_price="2")
    article.name = "Après"
    article.current_stock = 99  # modifié en mémoire mais pas enregistré
    article.save(update_fields=["name"])

    entry = AuditLog.objects.filter(action="update").get()
    assert list(entry.changes) == ["name"]


@pytest.mark.django_db
def test_passwords_and_login_timestamps_are_never_recorded(admin_client, create_user):
    user = create_user("bob", role="Vendeur")
    created = AuditLog.objects.get(action="create", object_id=str(user.pk), model_label="authentication.user")
    assert "password" not in created.changes

    user.set_password("Autre-Passw0rd!")
    user.last_login = timezone.now()
    user.save()
    assert not AuditLog.objects.filter(action="update", object_id=str(user.pk)).exists()


@pytest.mark.django_db
def test_failed_request_leaves_no_trace(admin_client):
    admin_client.post(ARTICLES, {"sku": "", "name": ""}, format="json")
    assert not AuditLog.objects.filter(model_label="inventory.article").exists()


@pytest.mark.django_db
def test_name_survives_deletion_of_the_account(create_user):
    user = create_user("carl", role="Vendeur")
    Article.objects.create(sku="C-1", name="X", purchase_price="1", sale_price="2")
    AuditLog.objects.filter(model_label="authentication.user").update(actor=user, actor_name="Carl")

    user.delete()

    entry = AuditLog.objects.filter(actor_name="Carl").first()
    assert entry.actor is None


# ---------------------------------------------------------------------------
# Le journal lui-même
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_entries_cannot_be_edited_or_deleted():
    Article.objects.create(sku="RO-1", name="X", purchase_price="1", sale_price="2")
    entry = AuditLog.objects.get()

    entry.object_repr = "falsifié"
    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()


@pytest.mark.django_db
def test_api_is_read_only(admin_client):
    admin_client.post(ARTICLES, article_payload(), format="json")
    entry_id = AuditLog.objects.get().id

    assert admin_client.post(LOGS, {}, format="json").status_code == 405
    assert admin_client.patch(f"{LOGS}{entry_id}/", {"object_repr": "x"}, format="json").status_code == 405
    assert admin_client.delete(f"{LOGS}{entry_id}/").status_code == 405


@pytest.mark.django_db
def test_access_follows_the_settings_permission(api_client, create_user):
    assert api_client.get(LOGS).status_code == 401

    api_client.force_authenticate(create_user("vera", role="Vendeur"))
    assert api_client.get(LOGS).status_code == 403

    api_client.force_authenticate(create_user("admin2", role="Admin"))
    assert api_client.get(LOGS).status_code == 200


@pytest.mark.django_db
def test_list_is_newest_first_and_can_be_filtered(admin_client):
    first = admin_client.post(ARTICLES, article_payload(), format="json").json()["id"]
    admin_client.patch(f"{ARTICLES}{first}/", {"sale_price": "9.00"}, format="json")
    admin_client.post(ARTICLES, article_payload(sku="CAH-1", name="Cahier"), format="json")

    everything = admin_client.get(LOGS).json()
    assert everything["count"] == 3
    assert "Cahier" in everything["results"][0]["object_repr"]

    updates = admin_client.get(LOGS, {"action": "update"}).json()
    assert [r["action_label"] for r in updates["results"]] == ["Modification"]

    only_user_rows = admin_client.get(LOGS, {"model_label": "authentication.user"}).json()
    assert only_user_rows["count"] == 0

    by_object = admin_client.get(LOGS, {"object_id": str(first)}).json()
    assert by_object["count"] == 2

    assert admin_client.get(LOGS, {"search": "Cahier"}).json()["count"] == 1
    assert admin_client.get(LOGS, {"search": "awa"}).json()["count"] == 3


@pytest.mark.django_db
def test_date_range_filter(admin_client):
    admin_client.post(ARTICLES, article_payload(), format="json")
    old = AuditLog.objects.get()
    AuditLog.objects.filter(pk=old.pk).update(timestamp=timezone.make_aware(datetime.datetime(2026, 1, 15, 10, 0)))
    admin_client.post(ARTICLES, article_payload(sku="NEW-1", name="Récent"), format="json")

    january = admin_client.get(LOGS, {"date_from": "2026-01-01", "date_to": "2026-01-31"}).json()
    assert january["count"] == 1
    assert admin_client.get(LOGS, {"date_from": "2026-02-01"}).json()["count"] == 1
