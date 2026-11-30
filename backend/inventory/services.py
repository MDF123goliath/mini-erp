"""Règles de gestion du stock et des livraisons.

Toute variation de stock passe par apply_stock_movement : le champ
Article.current_stock n'est jamais modifié ailleurs.
"""
import uuid

from django.db import transaction
from rest_framework.exceptions import ValidationError

from core.exceptions import Conflict

from .models import Article, Delivery, DeliveryLine, StockMovement
from datetime import timedelta
from django.utils import timezone
from .models import (
    Article,
    ArticleSupplier,
    Delivery,
    DeliveryLine,
    PurchaseOrder,
    PurchaseOrderLine,
    StockMovement,
)


@transaction.atomic
def apply_stock_movement(
    *, article_id, delta, movement_type, user=None, note="", delivery_line=None
):
    """Verrouille l'article, applique la variation et écrit le mouvement."""
    article = Article.objects.select_for_update().get(pk=article_id)
    new_stock = article.current_stock + delta
    if new_stock < 0:
        raise ValidationError(
            {"quantity": f"Stock insuffisant : {article.current_stock} en stock."}
        )
    article.current_stock = new_stock
    article.save(update_fields=["current_stock", "updated_at"])
    return StockMovement.objects.create(
        article=article,
        movement_type=movement_type,
        quantity=delta,
        stock_after=new_stock,
        delivery_line=delivery_line,
        created_by=user,
        note=note,
    )


def adjust_stock(*, article, quantity, user, note=""):
    """Ajustement manuel (inventaire, casse, correction)."""
    if quantity == 0:
        raise ValidationError({"quantity": "La quantité ne peut pas être nulle."})
    return apply_stock_movement(
        article_id=article.pk,
        delta=quantity,
        movement_type=StockMovement.MovementType.ADJUSTMENT,
        user=user,
        note=note,
    )


def _create_lines(delivery, lines):
    for line in lines:
        article = line["article"]
        unit_cost = line.get("unit_cost")
        DeliveryLine.objects.create(
            delivery=delivery,
            article=article,
            quantity=line["quantity"],
            unit_cost=article.purchase_price if unit_cost is None else unit_cost,
        )


@transaction.atomic
def create_delivery(*, supplier, delivery_date, note="", lines):
    # La référence dépend de l'identifiant : on la fixe juste après l'insertion.
    delivery = Delivery.objects.create(
        reference=f"TMP-{uuid.uuid4().hex}",
        supplier=supplier,
        delivery_date=delivery_date,
        note=note,
    )
    delivery.reference = f"LIV-{delivery_date.year}-{delivery.pk:06d}"
    delivery.save(update_fields=["reference", "updated_at"])
    _create_lines(delivery, lines)
    return delivery


@transaction.atomic
def update_delivery(delivery, *, lines=None, **fields):
    delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)
    if delivery.status != Delivery.Status.PENDING:
        raise Conflict("Seule une livraison en attente peut être modifiée.")
    for name, value in fields.items():
        setattr(delivery, name, value)
    delivery.save()
    if lines is not None:
        delivery.lines.all().delete()
        _create_lines(delivery, lines)
    return delivery


@transaction.atomic
def receive_delivery(delivery_id, user):
    """Réceptionne la livraison : une entrée de stock par ligne, en une transaction."""
    delivery = Delivery.objects.select_for_update().get(pk=delivery_id)
    if delivery.status != Delivery.Status.PENDING:
        raise Conflict("Cette livraison n'est plus en attente.")
    # Ordre fixe pour éviter les verrous croisés entre deux réceptions simultanées.
    for line in delivery.lines.order_by("article_id"):
        apply_stock_movement(
            article_id=line.article_id,
            delta=line.quantity,
            movement_type=StockMovement.MovementType.IN_DELIVERY,
            user=user,
            note=f"Livraison {delivery.reference}",
            delivery_line=line,
        )
    delivery.status = Delivery.Status.RECEIVED
    delivery.received_by = user
    delivery.save(update_fields=["status", "received_by", "updated_at"])
    return delivery


@transaction.atomic
def cancel_delivery(delivery_id):
    delivery = Delivery.objects.select_for_update().get(pk=delivery_id)
    if delivery.status != Delivery.Status.PENDING:
        raise Conflict("Seule une livraison en attente peut être annulée.")
    delivery.status = Delivery.Status.CANCELLED
    delivery.save(update_fields=["status", "updated_at"])
    return delivery


def _default_po_cost(article, supplier):
    link = ArticleSupplier.objects.filter(article=article, supplier=supplier).first()
    if link and link.supplier_price is not None:
        return link.supplier_price
    return article.purchase_price


def _create_po_lines(po, lines):
    for line in lines:
        article = line["article"]
        unit_cost = line.get("unit_cost")
        PurchaseOrderLine.objects.create(
            purchase_order=po,
            article=article,
            quantity=line["quantity"],
            unit_cost=_default_po_cost(article, po.supplier) if unit_cost is None else unit_cost,
        )


@transaction.atomic
def create_purchase_order(*, supplier, order_date, expected_date=None, note="", lines, user=None):
    if expected_date is None:
        lead_times = list(
            ArticleSupplier.objects.filter(
                supplier=supplier,
                article__in=[l["article"] for l in lines],
                lead_time_days__isnull=False,
            ).values_list("lead_time_days", flat=True)
        )
        if lead_times:
            expected_date = order_date + timedelta(days=max(lead_times))

    po = PurchaseOrder.objects.create(
        reference=f"TMP-{uuid.uuid4().hex}",
        supplier=supplier,
        order_date=order_date,
        expected_date=expected_date,
        created_by=user,
        note=note,
    )
    po.reference = f"CMD-{order_date.year}-{po.pk:06d}"
    po.save(update_fields=["reference", "updated_at"])
    _create_po_lines(po, lines)
    return po


@transaction.atomic
def update_purchase_order(po, *, lines=None, **fields):
    po = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if po.status != PurchaseOrder.Status.ORDERED:
        raise Conflict("Seule une commande non encore réceptionnée peut être modifiée.")
    for name, value in fields.items():
        setattr(po, name, value)
    po.save()
    if lines is not None:
        po.lines.all().delete()
        _create_po_lines(po, lines)
    return po


@transaction.atomic
def receive_purchase_order(po_id, user, *, lines=None, delivery_date=None, note=""):
    """Réceptionne tout ou partie d'un bon de commande et génère une livraison reçue."""
    po = PurchaseOrder.objects.select_for_update().get(pk=po_id)
    if po.status in (
        PurchaseOrder.Status.RECEIVED,
        PurchaseOrder.Status.CLOSED,
        PurchaseOrder.Status.CANCELLED,
    ):
        raise Conflict("Ce bon de commande est déjà clôturé.")

    po_lines = {line.article_id: line for line in po.lines.select_related("article")}
    if not lines:
        requested = [
            {"article": line.article, "quantity": line.remaining_quantity, "unit_cost": line.unit_cost}
            for line in po_lines.values()
            if line.remaining_quantity > 0
        ]
    else:
        requested = []
        seen = set()
        for item in lines:
            article = item["article"]
            if article.pk in seen:
                raise ValidationError({"lines": f"L'article {article.sku} apparaît plusieurs fois."})
            seen.add(article.pk)
            po_line = po_lines.get(article.pk)
            if po_line is None:
                raise ValidationError({"lines": f"L'article {article.sku} ne figure pas sur cette commande."})
            qty = item["quantity"]
            if qty > po_line.remaining_quantity:
                raise ValidationError(
                    {"lines": f"{article.sku} : quantité ({qty}) supérieure au reliquat ({po_line.remaining_quantity})."}
                )
            requested.append({"article": article, "quantity": qty, "unit_cost": po_line.unit_cost})

    if not requested:
        raise Conflict("Aucun article à réceptionner.")

    delivery_day = delivery_date or timezone.localdate()
    delivery = create_delivery(
        supplier=po.supplier,
        delivery_date=delivery_day,
        note=note or f"Réception de {po.reference}",
        lines=requested,
    )
    delivery.purchase_order = po
    delivery.save(update_fields=["purchase_order", "updated_at"])
    receive_delivery(delivery.pk, user)

    for item in requested:
        po_line = po_lines[item["article"].pk]
        po_line.received_quantity += item["quantity"]
        po_line.save(update_fields=["received_quantity", "updated_at"])

    all_done = all(line.remaining_quantity == 0 for line in po.lines.all())
    po.status = PurchaseOrder.Status.RECEIVED if all_done else PurchaseOrder.Status.PARTIAL
    po.save(update_fields=["status", "updated_at"])
    return po


@transaction.atomic
def cancel_purchase_order(po_id):
    po = PurchaseOrder.objects.select_for_update().get(pk=po_id)
    if po.status != PurchaseOrder.Status.ORDERED:
        raise Conflict("Seule une commande sans réception enregistrée peut être annulée.")
    po.status = PurchaseOrder.Status.CANCELLED
    po.save(update_fields=["status", "updated_at"])
    return po


@transaction.atomic
def close_purchase_order(po_id):
    """Clôture une commande partiellement reçue : le fournisseur ne livrera pas le reste.

    Le stock déjà reçu est conservé ; la commande n'attend plus rien et ne peut plus changer.
    """
    po = PurchaseOrder.objects.select_for_update().get(pk=po_id)
    if po.status != PurchaseOrder.Status.PARTIAL:
        raise Conflict("Seule une commande partiellement reçue peut être clôturée.")
    po.status = PurchaseOrder.Status.CLOSED
    po.save(update_fields=["status", "updated_at"])
    return po

