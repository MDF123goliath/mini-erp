from datetime import date

import pytest

from settings_app.models import CompanyHoliday, WorkSchedule
from settings_app.services import working_days

SCHEDULE = "/api/settings/schedule/"


@pytest.fixture
def admin_client(api_client, create_user):
    api_client.force_authenticate(create_user("awa", role="Admin"))
    return api_client


@pytest.mark.django_db
def test_default_schedule_is_monday_to_friday(admin_client):
    rows = admin_client.get(SCHEDULE).json()["results"]

    assert [r["weekday_label"] for r in rows][:2] == ["Lundi", "Mardi"]
    assert [r["is_working_day"] for r in rows] == [True] * 5 + [False] * 2
    assert (rows[0]["start_time"], rows[0]["end_time"], rows[0]["late_tolerance_min"]) == ("08:00:00", "17:00:00", 10)


@pytest.mark.django_db
def test_only_configuration_roles_can_read_the_schedule(api_client, create_user):
    api_client.force_authenticate(create_user("rachel", role="RH"))
    assert api_client.get(SCHEDULE).status_code == 403


@pytest.mark.django_db
def test_schedule_can_be_edited_but_not_created_or_deleted(admin_client):
    saturday = WorkSchedule.objects.get(weekday=5)

    ok = admin_client.patch(
        f"{SCHEDULE}{saturday.pk}/",
        {"is_working_day": True, "start_time": "09:00", "end_time": "13:00"}, format="json",
    )
    assert ok.status_code == 200 and ok.json()["is_working_day"] is True

    assert admin_client.patch(f"{SCHEDULE}{saturday.pk}/", {"end_time": "08:00"}, format="json").status_code == 400
    assert admin_client.post(SCHEDULE, {"weekday": 5}, format="json").status_code == 405
    assert admin_client.delete(f"{SCHEDULE}{saturday.pk}/").status_code == 405


@pytest.mark.django_db
def test_working_day_needs_hours_and_day_off_clears_them(admin_client):
    sunday = WorkSchedule.objects.get(weekday=6)
    assert admin_client.patch(f"{SCHEDULE}{sunday.pk}/", {"is_working_day": True}, format="json").status_code == 400

    monday = WorkSchedule.objects.get(weekday=0)
    off = admin_client.patch(f"{SCHEDULE}{monday.pk}/", {"is_working_day": False}, format="json").json()
    assert (off["start_time"], off["end_time"]) == (None, None)


@pytest.mark.django_db
def test_holidays_crud_and_year_filter(admin_client):
    url = "/api/settings/holidays/"
    assert admin_client.post(url, {"date": "2026-05-01", "label": "Fête du travail"}, format="json").status_code == 201
    assert admin_client.post(url, {"date": "2026-05-01", "label": "Doublon"}, format="json").status_code == 400
    admin_client.post(url, {"date": "2027-01-01", "label": "Nouvel an"}, format="json")

    assert admin_client.get(url, {"year": 2026}).json()["count"] == 1
    assert admin_client.get(url).json()["count"] == 2


@pytest.mark.django_db
def test_bonus_rules(admin_client, roles):
    url = "/api/settings/bonus-rules/"
    created = admin_client.post(
        url,
        {"name": "Prime vendeurs", "rule_type": "fixed", "value": "25000", "min_attendance_pct": "90",
         "role": roles["Vendeur"].pk},
        format="json",
    )
    assert created.status_code == 201
    assert created.json()["role_name"] == "Vendeur"
    assert created.json()["rule_type_label"] == "Montant fixe"

    invalid = admin_client.post(url, {"name": "X", "rule_type": "fixed", "value": "1", "min_attendance_pct": "120"}, format="json")
    assert invalid.status_code == 400
    assert admin_client.post(url, {"name": "X", "rule_type": "inconnu", "value": "1"}, format="json").status_code == 400


@pytest.mark.django_db
def test_working_days_skip_weekends_and_holidays():
    CompanyHoliday.objects.create(date=date(2026, 3, 4), label="Fête")

    days = working_days(date(2026, 3, 2), date(2026, 3, 8))

    assert days == [date(2026, 3, 2), date(2026, 3, 3), date(2026, 3, 5), date(2026, 3, 6)]
    assert working_days(date(2026, 3, 8), date(2026, 3, 2)) == []
