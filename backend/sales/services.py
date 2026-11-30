"""Règles de gestion des ventes, factures et paiements.

Les mouvements de stock passent toujours par inventory.services.apply_stock_movement
(verrouillage de l'article, stock jamais négatif, journal des mouvements).
"""
import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import Conflict
from inventory.models import StockMovement
from inventory.services import apply_stock_movement
from settings_app.models import CompanyProfile

from .models import Invoice, Payment, Sale, SaleLine

CENTS = Decimal("0.01")
MovementType = StockMovement.MovementType


def _money(value):
    return Decimal(value).quantize(CENTS, rounding=ROUND_HALF_UP)


def tax_rate():
    """Taux de taxe en % : réglé dans Configuration > Entreprise (0 par défaut)."""
    return Decimal(str(CompanyProfile.get().tax_rate))


def _return_stock(sale, note):
    """Remet en stock toutes les lignes (annulation, expiration)."""
    for line in sale.lines.order_by("article_id"):
        apply_stock_movement(
            article_id=line.article_id,
            delta=line.quantity,
            movement_type=MovementType.RELEASE,
            note=note,
        )


@transaction.atomic
def issue_invoice(sale):
    subtotal = sale.total_amount
    tax = _money(subtotal * tax_rate() / 100)
    invoice = Invoice.objects.create(
        number=f"TMP-{uuid.uuid4().hex}",
        sale=sale,
        issue_date=timezone.localdate(),
        subtotal=subtotal,
        tax_amount=tax,
        total_amount=subtotal + tax,
    )
    invoice.number = f"FAC-{invoice.issue_date.year}-{invoice.pk:06d}"
    invoice.save(update_fields=["number", "updated_at"])
    return invoice


@transaction.atomic
def expire_reservations(now=None):
    """Libère le stock des réservations échues. Retourne leur nombre."""
    now = now or timezone.now()
    due = list(
        Sale.objects.filter(
            sale_type=Sale.SaleType.RESERVATION,
            status=Sale.Status.PENDING,
            reservation_expiry__lt=now,
        ).values_list("pk", flat=True)
    )
    expired = 0
    for pk in due:
        sale = Sale.objects.select_for_update().get(pk=pk)
        if sale.status != Sale.Status.PENDING:
            continue
        _return_stock(sale, f"Réservation expirée {sale.reference}")
        sale.status = Sale.Status.EXPIRED
        sale.save(update_fields=["status", "updated_at"])
        expired += 1
    return expired


@transaction.atomic
def create_sale(
    *, seller, sale_type, lines, customer=None, discount_amount=0, reservation_expiry=None
):
    # Le stock gardé par des réservations échues redevient disponible.
    expire_reservations()

    is_reservation = sale_type == Sale.SaleType.RESERVATION
    sale = Sale.objects.create(
        reference=f"TMP-{uuid.uuid4().hex}",
        customer=customer,
        seller=seller,
        sale_type=sale_type,
        status=Sale.Status.PENDING,
        reservation_expiry=reservation_expiry if is_reservation else None,
        discount_amount=discount_amount,
    )
    sale.reference = f"VTE-{sale.sale_date.year}-{sale.pk:06d}"

    subtotal = Decimal("0")
    # Ordre fixe par article : évite les verrous croisés entre deux ventes simultanées.
    for item in sorted(lines, key=lambda line: line["article"].pk):
        article = item["article"]
        quantity = item["quantity"]
        unit_price = _money(article.sale_price)
        line_total = unit_price * quantity
        SaleLine.objects.create(
            sale=sale,
            article=article,
            quantity=quantity,
            unit_price=unit_price,
            unit_cost=_money(article.purchase_price),
            line_total=line_total,
        )
        subtotal += line_total
        try:
            apply_stock_movement(
                article_id=article.pk,
                delta=-quantity,
                movement_type=(
                    MovementType.RESERVATION if is_reservation else MovementType.OUT_SALE
                ),
                user=seller,
                note=f"{'Réservation' if is_reservation else 'Vente'} {sale.reference}",
            )
        except ValidationError:
            raise ValidationError(
                {"lines": f"Stock insuffisant pour {article.sku} ({article.name})."}
            )

    discount = _money(discount_amount)
    if discount > subtotal:
        raise ValidationError(
            {"discount_amount": "La remise dépasse le total des articles."}
        )
    sale.total_amount = subtotal - discount
    sale.discount_amount = discount
    if not is_reservation:
        sale.status = Sale.Status.CONFIRMED
    sale.save()
    if not is_reservation:
        issue_invoice(sale)
    return sale


@transaction.atomic
def confirm_reservation(sale_id):
    """Transforme une réservation en vente : le stock est déjà sorti, on facture."""
    sale = Sale.objects.select_for_update().get(pk=sale_id)
    if sale.sale_type != Sale.SaleType.RESERVATION or sale.status != Sale.Status.PENDING:
        raise Conflict("Seule une réservation en attente peut être confirmée.")
    if sale.reservation_expiry and sale.reservation_expiry < timezone.now():
        raise Conflict("Cette réservation a expiré.")
    sale.status = Sale.Status.CONFIRMED
    sale.save(update_fields=["status", "updated_at"])
    issue_invoice(sale)
    return sale


@transaction.atomic
def cancel_sale(sale_id):
    sale = Sale.objects.select_for_update().get(pk=sale_id)
    if sale.status == Sale.Status.PENDING:
        _return_stock(sale, f"Annulation de la réservation {sale.reference}")
    elif sale.status == Sale.Status.CONFIRMED:
        invoice = sale.invoice
        if invoice.payments.exists():
            raise Conflict(
                "Des paiements sont enregistrés : la vente ne peut plus être annulée."
            )
        _return_stock(sale, f"Annulation de la vente {sale.reference}")
        invoice.status = Invoice.Status.CANCELLED
        invoice.save(update_fields=["status", "updated_at"])
    else:
        raise Conflict("Cette vente ne peut plus être annulée.")
    sale.status = Sale.Status.CANCELLED
    sale.save(update_fields=["status", "updated_at"])
    return sale


@transaction.atomic
def record_payment(*, invoice_id, payment_method, amount, user, transaction_ref=""):
    invoice = Invoice.objects.select_for_update().select_related("sale").get(pk=invoice_id)
    if invoice.status != Invoice.Status.ISSUED:
        raise Conflict("Cette facture n'accepte plus de paiement.")

    amount = _money(amount)
    paid = invoice.payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    remaining = invoice.total_amount - paid
    if amount > remaining:
        raise ValidationError(
            {"amount": f"Le montant dépasse le reste à payer ({remaining})."}
        )

    payment = Payment.objects.create(
        invoice=invoice,
        payment_method=payment_method,
        amount=amount,
        transaction_ref=transaction_ref,
        recorded_by=user,
    )
    if paid + amount == invoice.total_amount:
        invoice.status = Invoice.Status.PAID
        invoice.save(update_fields=["status", "updated_at"])
        invoice.sale.status = Sale.Status.PAID
        invoice.sale.save(update_fields=["status", "updated_at"])
    return payment
