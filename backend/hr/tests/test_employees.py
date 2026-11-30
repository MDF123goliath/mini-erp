import re
from datetime import timedelta

import pytest
from django.utils import timezone

from hr.models import Sanction

URL = "/api/hr/employees/"

NEW = {"first_name": "Paul", "last_name": "Martin", "hire_date": "2025-02-01", "base_salary": "150000.00"}


@pytest.mark.django_db
def test_create_employee_generates_matricule(rh_client):
    response = rh_client.post(URL, NEW, format="json")

    assert response.status_code == 201, response.json()
    body = response.json()
    assert re.fullmatch(r"EMP-\d{5}", body["matricule"])
    assert (body["status"], body["current_status"], body["full_name"]) == ("active", "active", "Paul Martin")


@pytest.mark.django_db
def test_custom_matricule_must_be_unique_and_is_frozen(rh_client):
    first = rh_client.post(URL, {**NEW, "matricule": "A-100"}, format="json")
    assert first.json()["matricule"] == "A-100"

    assert rh_client.post(URL, {**NEW, "matricule": "A-100"}, format="json").status_code == 400
    changed = rh_client.patch(f"{URL}{first.json()['id']}/", {"matricule": "A-200"}, format="json")
    assert changed.status_code == 400


@pytest.mark.django_db
def test_validation_and_read_only_status(rh_client):
    assert rh_client.post(URL, {**NEW, "base_salary": "-1"}, format="json").status_code == 400

    created = rh_client.post(URL, {**NEW, "status": "dismissed"}, format="json").json()
    assert created["status"] == "active"  # le statut ne se fixe pas à la main


@pytest.mark.django_db
def test_employees_cannot_be_deleted(api_client, create_user, employee):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    assert api_client.delete(f"{URL}{employee.pk}/").status_code == 405


@pytest.mark.django_db
def test_only_hr_roles_have_access(api_client, create_user, employee):
    api_client.force_authenticate(create_user("vanessa", role="Vendeur"))
    assert api_client.get(URL).status_code == 403
    api_client.force_authenticate(None)
    assert api_client.get(URL).status_code == 401


@pytest.mark.django_db
def test_available_users_excludes_linked_accounts(rh_client, create_user, make_employee):
    linked = create_user("lea")
    create_user("max")
    make_employee(user=linked)

    names = [u["username"] for u in rh_client.get(f"{URL}available-users/").json()]

    assert "max" in names and "lea" not in names

    duplicate = rh_client.post(URL, {**NEW, "user": linked.pk}, format="json")
    assert duplicate.status_code == 400


@pytest.mark.django_db
def test_current_status_filter_follows_sanctions(rh_client, rh_user, make_employee):
    today = timezone.localdate()
    suspended = make_employee("Sam", "Suspendu")
    make_employee("Ada", "Active")
    Sanction.objects.create(
        employee=suspended, sanction_type="suspension", reason="Retards",
        start_date=today - timedelta(days=1), end_date=today + timedelta(days=1), issued_by=rh_user,
    )

    result = rh_client.get(URL, {"current_status": "suspended"}).json()

    assert [e["full_name"] for e in result["results"]] == ["Sam Suspendu"]
    assert result["results"][0]["current_status"] == "suspended"
    assert rh_client.get(URL, {"current_status": "active"}).json()["count"] == 1
    assert rh_client.get(URL, {"search": "suspendu"}).json()["count"] == 1
