from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from hr.models import Attendance
from inventory.models import Article, Supplier
from dashboard.tests.conftest import at

URL = "/api/dashboard/overview/"


def overview(client, year=2025):
    return client.get(URL, {"year": year})


@pytest.mark.django_db
def test_sales_by_month_counts_only_real_revenue(admin_client, make_article, make_sale):
    item = make_article("A-1", price="10.00")
    make_sale(at(2025, 1, 10), [(item, 2)])                       # 20
    make_sale(at(2025, 1, 25), [(item, 3)], status="paid")        # 30
    make_sale(at(2025, 3, 5), [(item, 5)])                        # 50
    make_sale(at(2025, 3, 6), [(item, 9)], status="cancelled")    # exclue
    make_sale(at(2025, 4, 1), [(item, 9)], status="pending")      # réservation : exclue
    make_sale(at(2024, 12, 31), [(item, 7)])                      # autre année

    sales = overview(admin_client).json()["sales"]

    by_month = {m["month"]: m for m in sales["by_month"]}
    assert len(sales["by_month"]) == 12
    assert (by_month[1]["total"], by_month[1]["count"]) == ("50.00", 2)
    assert (by_month[3]["total"], by_month[3]["count"]) == ("50.00", 1)
    assert by_month[2] == {"month": 2, "total": "0.00", "count": 0}
    assert by_month[4]["total"] == "0.00"
    assert (sales["year_total"], sales["count"]) == ("100.00", 3)


@pytest.mark.django_db
def test_deliveries_by_month_counts_only_received(admin_client, make_article, make_delivery):
    a, b = make_article("A-1"), make_article("B-1")
    make_delivery(date(2025, 2, 3), [(a, 10, "2.00"), (b, 5, "4.00")])   # 20 + 20
    make_delivery(date(2025, 2, 20), [(a, 4, "2.50")])                     # 10
    make_delivery(date(2025, 6, 1), [(a, 100, "1.00")], received=False)    # en attente : exclue
    make_delivery(date(2024, 2, 1), [(a, 100, "1.00")])                    # autre année

    deliveries = overview(admin_client).json()["deliveries"]

    february = deliveries["by_month"][1]
    assert (february["count"], february["quantity"], february["cost"]) == (2, 19, "50.00")
    assert deliveries["by_month"][5] == {"month": 6, "count": 0, "quantity": 0, "cost": "0.00"}
    assert (deliveries["year_count"], deliveries["year_quantity"]) == (2, 19)


@pytest.mark.django_db
def test_best_selling_article_ranking(admin_client, make_article, make_sale):
    stylo = make_article("STY", price="2.00")
    cahier = make_article("CAH", price="50.00")
    regle = make_article("REG", price="1.00")
    make_sale(at(2025, 5, 1), [(stylo, 30), (cahier, 3)])
    make_sale(at(2025, 6, 1), [(regle, 30)])                         # même quantité que le stylo
    make_sale(at(2025, 7, 1), [(cahier, 100)], status="cancelled")   # ne compte pas

    top = overview(admin_client).json()["top_articles"]

    assert [a["sku"] for a in top] == ["STY", "REG", "CAH"]  # égalité départagée par le chiffre d'affaires
    assert (top[0]["quantity"], top[0]["revenue"]) == (30, "60.00")
    assert overview(admin_client, 2023).json()["top_articles"] == []


@pytest.mark.django_db
def test_totals_count_only_active_records(admin_client, make_article, make_employee, seller):
    from hr.services import issue_sanction

    make_article("A-1", stock=100, alert_threshold=5)
    make_article("A-2", stock=3, alert_threshold=5)               # stock bas
    make_article("A-3", stock=0, alert_threshold=5, is_active=False)  # désactivé
    Supplier.objects.create(name="Actif")
    Supplier.objects.create(name="Inactif", is_active=False)
    make_employee("Ada", "Active")
    fired = make_employee("Fred", "Renvoye")
    issue_sanction(employee=fired, issued_by=seller, sanction_type="dismissal",
                   reason="Faute", start_date=date(2025, 1, 5))

    totals = overview(admin_client).json()["totals"]

    assert totals["articles"] == 2
    assert totals["suppliers"] == 1
    assert totals["low_stock"] == 1
    assert totals["employees"] == 1


def attend(employee, days):
    Attendance.objects.bulk_create(
        [Attendance(employee=employee, date=d, status="present", check_in=time(8, 0)) for d in days]
    )


def weekdays_of_2025():
    return [date(2025, 1, 1) + timedelta(days=i) for i in range(365)
            if (date(2025, 1, 1) + timedelta(days=i)).weekday() < 5]


@pytest.mark.django_db
def test_most_and_least_present_staff(admin_client, make_employee):
    days = weekdays_of_2025()
    assidue = make_employee("Ada", "Assidue")
    moyen = make_employee("Max", "Moyen")
    irregulier = make_employee("Ivan", "Irregulier")
    attend(assidue, days)
    attend(moyen, days[: int(len(days) * 0.8)])
    attend(irregulier, days[: len(days) // 2])

    attendance = overview(admin_client).json()["attendance"]

    assert attendance["ranked_count"] == 3
    assert attendance["most_present"]["employee_name"] == "Ada Assidue"
    assert attendance["most_present"]["attendance_rate"] == 100.0
    assert attendance["least_present"]["employee_name"] == "Ivan Irregulier"
    assert 49 < attendance["least_present"]["attendance_rate"] < 51


@pytest.mark.django_db
def test_attendance_edge_cases(admin_client, make_employee):
    empty = overview(admin_client).json()["attendance"]
    assert empty == {"ranked_count": 0, "most_present": None, "least_present": None}

    attend(make_employee("Solo", "Seul"), weekdays_of_2025())
    one = overview(admin_client).json()["attendance"]
    assert one["most_present"]["employee_name"] == "Solo Seul"
    assert one["least_present"] is None  # pas de « moins présent » avec un seul employé


@pytest.mark.django_db
def test_year_defaults_to_current_and_years_list(admin_client, make_sale, make_article):
    make_sale(at(2023, 5, 1), [(make_article("A-1"), 1)])
    current = timezone.localdate().year

    body = admin_client.get(URL).json()

    assert body["year"] == current
    assert body["years"][0] == 2023 and body["years"][-1] == current


@pytest.mark.django_db
@pytest.mark.parametrize("year", ["abc", "1999", "2101"])
def test_invalid_year(admin_client, year):
    assert admin_client.get(URL, {"year": year}).status_code == 400


@pytest.mark.django_db
def test_blocks_follow_the_roles_access(api_client, create_user, make_article, make_sale, make_employee):
    make_sale(at(2025, 1, 10), [(make_article("A-1"), 1)])
    make_employee()

    def body_for(role):
        api_client.force_authenticate(create_user(f"u_{role}", role=role))
        return overview(api_client).json()

    vendeur = body_for("Vendeur")      # ventes + articles en lecture, pas de personnel
    assert vendeur["access"] == {"inventory": True, "sales": True, "hr": False}
    assert vendeur["attendance"] is None and vendeur["totals"]["employees"] is None
    assert vendeur["sales"] is not None and vendeur["totals"]["articles"] == 1

    magasinier = body_for("Magasinier")  # articles seulement
    assert magasinier["access"] == {"inventory": True, "sales": False, "hr": False}
    assert magasinier["sales"] is None and magasinier["top_articles"] is None
    assert magasinier["deliveries"] is not None

    rh = body_for("RH")                # personnel seulement
    assert rh["access"] == {"inventory": False, "sales": False, "hr": True}
    assert rh["totals"] == {"employees": 1, "articles": None, "suppliers": None, "low_stock": None}
    assert rh["attendance"] is not None and rh["deliveries"] is None


@pytest.mark.django_db
def test_requires_dashboard_access(api_client, create_user, roles):
    from authentication.services import READ_ONLY, ensure_role
    from authentication.models import User

    no_dashboard = ensure_role("Sans tableau", "Ventes seulement", {"sales": READ_ONLY})
    api_client.force_authenticate(User.objects.create_user("x", "x@example.com", "S3cret-Passw0rd!", role=no_dashboard))

    assert api_client.get(URL).status_code == 403
    api_client.force_authenticate(None)
    assert api_client.get(URL).status_code == 401
