"""Rapport de gestion : marges, créances, stock valorisé et achats.

Comme pour la vue d'ensemble, chaque bloc n'est calculé que si le rôle peut lire le module
d'origine des données : les ventes pour le chiffre d'affaires, les articles pour le stock.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone

from inventory.models import Article, Delivery, DeliveryLine, PurchaseOrder, PurchaseOrderLine
from sales.models import Invoice, Payment, Sale, SaleLine

from .services import REVENUE_STATUSES

ZERO = Decimal("0")
TOP = 5
MAX_PERIOD_DAYS = 1830  # environ cinq ans
LATE_INVOICES = 10
# (clé, ancienneté minimale en jours, maximale ou None) : balance âgée des factures impayées
AGE_BUCKETS = [("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("90+", 91, None)]

_MONEY = DecimalField(max_digits=18, decimal_places=2)


def _money(value):
    return f"{(value or ZERO):.2f}"


def _rate(part, whole):
    """Pourcentage arrondi à 0,1, ou None quand il n'y a rien à diviser."""
    return round(float(part) / float(whole) * 100, 1) if whole else None


def _line_cost():
    """Coût d'une ligne de vente : prix d'achat figé, sinon prix d'achat actuel de l'article."""
    return ExpressionWrapper(
        F("quantity") * Coalesce(F("unit_cost"), F("article__purchase_price")), output_field=_MONEY
    )


def _months(start, end):
    months, cursor = [], date(start.year, start.month, 1)
    while cursor <= end:
        months.append(cursor)
        cursor = date(cursor.year + cursor.month // 12, cursor.month % 12 + 1, 1)
    return months


def _sales_in(start, end):
    return Sale.objects.filter(
        status__in=REVENUE_STATUSES, sale_date__date__gte=start, sale_date__date__lte=end
    )


def open_invoices(today):
    """Factures émises qui ne sont pas soldées, avec leur reste à payer et leur ancienneté."""
    rows = (
        Invoice.objects.filter(status=Invoice.Status.ISSUED)
        .select_related("sale__customer")
        .annotate(paid=Coalesce(Sum("payments__amount"), Value(ZERO), output_field=_MONEY))
    )
    result = []
    for invoice in rows:
        balance = invoice.total_amount - invoice.paid
        if balance > 0:
            result.append({"invoice": invoice, "balance": balance, "age": (today - invoice.issue_date).days})
    return result


def summary_block(start, end, today):
    sales = _sales_in(start, end)
    totals = sales.aggregate(revenue=Sum("total_amount"), count=Count("id"))
    lines = SaleLine.objects.filter(sale__in=sales)
    cost = lines.annotate(line_cost=_line_cost()).aggregate(cost=Sum("line_cost"))["cost"] or ZERO
    revenue, count = totals["revenue"] or ZERO, totals["count"]
    margin = revenue - cost
    collected = Payment.objects.filter(
        paid_at__date__gte=start, paid_at__date__lte=end
    ).exclude(invoice__status=Invoice.Status.CANCELLED).aggregate(total=Sum("amount"))["total"]
    unpaid = open_invoices(today)
    return {
        "revenue": _money(revenue),
        "cost_of_goods": _money(cost),
        "gross_margin": _money(margin),
        "margin_rate": _rate(margin, revenue),
        "sales_count": count,
        "average_basket": _money(revenue / count if count else ZERO),
        "collected": _money(collected),
        "receivable": _money(sum((row["balance"] for row in unpaid), ZERO)),
        # Vrai si une ligne n'a pas de coût figé : la marge utilise alors le prix d'achat actuel.
        "cost_is_estimated": lines.filter(unit_cost__isnull=True).exists(),
    }


def by_month_block(start, end):
    sales = _sales_in(start, end)
    revenue = {
        row["month"].date() if hasattr(row["month"], "date") else row["month"]: row
        for row in sales.annotate(month=TruncMonth("sale_date"))
        .values("month")
        .annotate(total=Sum("total_amount"), count=Count("id"))
    }
    costs = {
        (row["month"].date() if hasattr(row["month"], "date") else row["month"]): row["cost"]
        for row in SaleLine.objects.filter(sale__in=sales)
        .annotate(month=TruncMonth("sale__sale_date"), line_cost=_line_cost())
        .values("month")
        .annotate(cost=Sum("line_cost"))
    }
    result = []
    for month in _months(start, end):
        row = revenue.get(month)
        total = row["total"] if row else ZERO
        result.append(
            {
                "month": month.strftime("%Y-%m"),
                "revenue": _money(total),
                "margin": _money(total - (costs.get(month) or ZERO)),
                "count": row["count"] if row else 0,
            }
        )
    return result


def top_customers_block(start, end, today):
    rows = (
        _sales_in(start, end)
        .values("customer_id", "customer__name")
        .annotate(revenue=Sum("total_amount"), count=Count("id"))
        .order_by("-revenue", "customer__name")[:TOP]
    )
    due = {}
    for row in open_invoices(today):
        key = row["invoice"].sale.customer_id
        due[key] = due.get(key, ZERO) + row["balance"]
    return [
        {
            "id": r["customer_id"],
            "name": r["customer__name"],  # None = vente sans client enregistré
            "sales_count": r["count"],
            "revenue": _money(r["revenue"]),
            "balance_due": _money(due.get(r["customer_id"])),
        }
        for r in rows
    ]


def top_articles_block(start, end):
    """Articles les plus rentables. La marge ignore les remises accordées sur l'ensemble de la vente."""
    rows = (
        SaleLine.objects.filter(sale__in=_sales_in(start, end))
        .annotate(line_cost=_line_cost())
        .values("article_id", "article__sku", "article__name")
        .annotate(quantity=Sum("quantity"), revenue=Sum("line_total"), cost=Sum("line_cost"))
        .annotate(margin=F("revenue") - F("cost"))
        .order_by("-margin", "article__sku")[:TOP]
    )
    return [
        {
            "id": r["article_id"],
            "sku": r["article__sku"],
            "name": r["article__name"],
            "quantity": r["quantity"],
            "revenue": _money(r["revenue"]),
            "margin": _money(r["margin"]),
        }
        for r in rows
    ]


def receivables_block(today):
    rows = open_invoices(today)
    buckets = []
    for key, low, high in AGE_BUCKETS:
        inside = [r for r in rows if r["age"] >= low and (high is None or r["age"] <= high)]
        buckets.append(
            {"key": key, "count": len(inside), "amount": _money(sum((r["balance"] for r in inside), ZERO))}
        )
    oldest = sorted(rows, key=lambda r: (-r["age"], r["invoice"].number))[:LATE_INVOICES]
    return {
        "as_of": today.isoformat(),
        "total": _money(sum((r["balance"] for r in rows), ZERO)),
        "count": len(rows),
        "buckets": buckets,
        "oldest": [
            {
                "number": r["invoice"].number,
                "customer_name": r["invoice"].sale.customer.name if r["invoice"].sale.customer else None,
                "issue_date": r["invoice"].issue_date.isoformat(),
                "age_days": r["age"],
                "total": _money(r["invoice"].total_amount),
                "balance": _money(r["balance"]),
            }
            for r in oldest
        ],
    }


def stock_block():
    cost_value = ExpressionWrapper(F("current_stock") * F("purchase_price"), output_field=_MONEY)
    sale_value = ExpressionWrapper(F("current_stock") * F("sale_price"), output_field=_MONEY)
    articles = Article.objects.filter(is_active=True)
    rows = (
        articles.annotate(cost_value=cost_value, sale_value=sale_value)
        .values("category__name")
        .annotate(
            articles=Count("id"), units=Sum("current_stock"), cost=Sum("cost_value"), sale=Sum("sale_value")
        )
        .order_by("-cost", "category__name")
    )
    categories = [
        {
            "name": r["category__name"],  # None = sans catégorie
            "articles": r["articles"],
            "units": r["units"] or 0,
            "cost_value": _money(r["cost"]),
            "sale_value": _money(r["sale"]),
        }
        for r in rows
    ]
    low = articles.filter(current_stock__lte=F("alert_threshold")).order_by("current_stock", "sku")
    return {
        "units": sum(c["units"] for c in categories),
        "cost_value": _money(sum((Decimal(c["cost_value"]) for c in categories), ZERO)),
        "sale_value": _money(sum((Decimal(c["sale_value"]) for c in categories), ZERO)),
        "by_category": categories,
        "low_stock_count": low.count(),
        "low_stock": [
            {"sku": a.sku, "name": a.name, "stock": a.current_stock, "threshold": a.alert_threshold}
            for a in low[:LATE_INVOICES]
        ],
    }


def purchases_block(start, end):
    received = Delivery.objects.filter(
        status=Delivery.Status.RECEIVED, delivery_date__gte=start, delivery_date__lte=end
    )
    line_cost = ExpressionWrapper(F("quantity") * F("unit_cost"), output_field=_MONEY)
    received_cost = (
        DeliveryLine.objects.filter(delivery__in=received)
        .annotate(line_cost=line_cost)
        .aggregate(total=Sum("line_cost"))["total"]
    )
    remaining = ExpressionWrapper(
        (F("quantity") - F("received_quantity")) * F("unit_cost"), output_field=_MONEY
    )
    open_orders = PurchaseOrder.objects.filter(
        status__in=[PurchaseOrder.Status.ORDERED, PurchaseOrder.Status.PARTIAL]
    )
    committed = (
        PurchaseOrderLine.objects.filter(purchase_order__in=open_orders)
        .annotate(remaining_cost=remaining)
        .aggregate(total=Sum("remaining_cost"))["total"]
    )
    return {
        "received_count": received.count(),
        "received_cost": _money(received_cost),
        "open_orders_count": open_orders.count(),
        "open_orders_remaining": _money(committed),
    }


def management_report(user, start, end):
    permissions = user.get_module_permissions()
    can = lambda module: permissions.get(module, {}).get("can_read", False)  # noqa: E731
    access = {"sales": can("sales"), "inventory": can("inventory")}
    today = timezone.localdate()
    return {
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "access": access,
        "summary": summary_block(start, end, today) if access["sales"] else None,
        "by_month": by_month_block(start, end) if access["sales"] else None,
        "top_customers": top_customers_block(start, end, today) if access["sales"] else None,
        "top_articles": top_articles_block(start, end) if access["sales"] else None,
        "receivables": receivables_block(today) if access["sales"] else None,
        "stock": stock_block() if access["inventory"] else None,
        "purchases": purchases_block(start, end) if access["inventory"] else None,
    }


def default_period():
    today = timezone.localdate()
    return date(today.year, 1, 1), today


def check_period(start, end):
    """Message d'erreur si la période est incohérente, sinon None."""
    if start > end:
        return "La date de début doit précéder la date de fin."
    if (end - start) > timedelta(days=MAX_PERIOD_DAYS):
        return "La période ne peut pas dépasser cinq ans."
    return None
