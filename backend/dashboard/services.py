"""Agrégations du tableau de bord.

Chaque bloc n'est calculé que si le rôle a accès au module d'origine des données :
le tableau de bord ne doit jamais révéler ce que le module source refuserait.
"""
from datetime import date
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Min, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from hr.models import Employee
from hr.services import attendance_summary
from inventory.models import Article, Delivery, DeliveryLine, Supplier
from sales.models import Sale, SaleLine

# Une vente compte dans le chiffre d'affaires dès qu'elle est confirmée (hors réservation
# en attente, annulation ou expiration).
REVENUE_STATUSES = [Sale.Status.CONFIRMED, Sale.Status.PAID]
TOP_ARTICLES = 5


def _money(value):
    return f"{(value or Decimal('0')):.2f}"


def _first_year(queryset, field):
    first = queryset.aggregate(first=Min(field))["first"]
    return first.year if first else None


def sales_block(year):
    rows = (
        Sale.objects.filter(status__in=REVENUE_STATUSES, sale_date__year=year)
        .annotate(month=TruncMonth("sale_date"))
        .values("month")
        .annotate(total=Sum("total_amount"), count=Count("id"))
    )
    by_month = {row["month"].month: row for row in rows}
    months = [
        {
            "month": m,
            "total": _money(by_month[m]["total"]) if m in by_month else "0.00",
            "count": by_month[m]["count"] if m in by_month else 0,
        }
        for m in range(1, 13)
    ]
    return {
        "year_total": _money(sum((r["total"] for r in by_month.values()), Decimal("0"))),
        "count": sum(r["count"] for r in by_month.values()),
        "by_month": months,
    }


def deliveries_block(year):
    received = Delivery.objects.filter(status=Delivery.Status.RECEIVED, delivery_date__year=year)
    counts = {
        row["month"].month: row["count"]
        for row in received.annotate(month=TruncMonth("delivery_date"))
        .values("month")
        .annotate(count=Count("id"))
    }
    line_cost = ExpressionWrapper(
        F("quantity") * F("unit_cost"), output_field=DecimalField(max_digits=16, decimal_places=2)
    )
    lines = {
        row["month"].month: row
        for row in DeliveryLine.objects.filter(delivery__in=received)
        .annotate(month=TruncMonth("delivery__delivery_date"), line_cost=line_cost)
        .values("month")
        .annotate(qty=Sum("quantity"), total_cost=Sum("line_cost"))
    }
    months = [
        {
            "month": m,
            "count": counts.get(m, 0),
            "quantity": lines[m]["qty"] if m in lines else 0,
            "cost": _money(lines[m]["total_cost"]) if m in lines else "0.00",
        }
        for m in range(1, 13)
    ]
    return {
        "year_count": sum(counts.values()),
        "year_quantity": sum(m["quantity"] for m in months),
        "by_month": months,
    }


def top_articles(year):
    rows = (
        SaleLine.objects.filter(sale__status__in=REVENUE_STATUSES, sale__sale_date__year=year)
        .values("article_id", "article__sku", "article__name")
        .annotate(qty=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-qty", "-revenue", "article__sku")[:TOP_ARTICLES]
    )
    return [
        {
            "id": r["article_id"],
            "sku": r["article__sku"],
            "name": r["article__name"],
            "quantity": r["qty"],
            "revenue": _money(r["revenue"]),
        }
        for r in rows
    ]


def attendance_block(year):
    rows = attendance_summary(date(year, 1, 1), date(year, 12, 31))
    ranked = [r for r in rows if r["attendance_rate"] is not None]

    def pick(row):
        return {
            "employee_name": row["employee_name"],
            "matricule": row["matricule"],
            "attendance_rate": row["attendance_rate"],
            "present_days": row["present_days"],
            "absent_days": row["absent_days"],
            "expected_days": row["expected_days"],
        }

    return {
        "ranked_count": len(ranked),
        "most_present": pick(ranked[0]) if ranked else None,
        # Avec un seul employé classé, il n'y a pas de « moins présent ».
        "least_present": pick(ranked[-1]) if len(ranked) > 1 else None,
    }


def overview(user, year):
    permissions = user.get_module_permissions()
    can = lambda module: permissions.get(module, {}).get("can_read", False)  # noqa: E731
    access = {"inventory": can("inventory"), "sales": can("sales"), "hr": can("hr")}
    current_year = timezone.localdate().year

    first_years = [current_year]
    if access["sales"]:
        first_years.append(_first_year(Sale.objects, "sale_date"))
    if access["inventory"]:
        first_years.append(_first_year(Delivery.objects, "delivery_date"))
    if access["hr"]:
        first_years.append(_first_year(Employee.objects, "hire_date"))
    years = list(range(min(y for y in first_years if y), current_year + 1))

    return {
        "year": year,
        "years": years,
        "access": access,
        "totals": {
            "employees": Employee.objects.filter(status=Employee.Status.ACTIVE).count()
            if access["hr"] else None,
            "articles": Article.objects.filter(is_active=True).count()
            if access["inventory"] else None,
            "suppliers": Supplier.objects.filter(is_active=True).count()
            if access["inventory"] else None,
            "low_stock": Article.objects.filter(
                is_active=True, current_stock__lte=F("alert_threshold")
            ).count() if access["inventory"] else None,
        },
        "sales": sales_block(year) if access["sales"] else None,
        "deliveries": deliveries_block(year) if access["inventory"] else None,
        "top_articles": top_articles(year) if access["sales"] else None,
        "attendance": attendance_block(year) if access["hr"] else None,
    }
