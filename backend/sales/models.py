from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import BaseModel


class Customer(BaseModel):
    name = models.CharField("nom", max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    address = models.TextField("adresse", blank=True)

    class Meta:
        db_table = "customer"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PaymentMethod(BaseModel):
    name = models.CharField("nom", max_length=50, unique=True)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        db_table = "payment_method"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Sale(BaseModel):
    """Vente ou réservation.

    achat        -> confirmée tout de suite : stock sorti, facture émise.
    réservation  -> en attente : stock mis de côté jusqu'à confirmation,
                    annulation ou expiration.
    """

    class SaleType(models.TextChoices):
        PURCHASE = "purchase", "Achat"
        RESERVATION = "reservation", "Réservation"

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        CONFIRMED = "confirmed", "Confirmée"
        PAID = "paid", "Payée"
        CANCELLED = "cancelled", "Annulée"
        EXPIRED = "expired", "Expirée"

    reference = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey(
        Customer, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sales",
    )
    # Compte qui a enregistré la vente. Sera rattaché à l'employé (module hr) plus tard.
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sales"
    )
    sale_type = models.CharField(max_length=20, choices=SaleType.choices)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    sale_date = models.DateTimeField(default=timezone.now)
    reservation_expiry = models.DateTimeField(null=True, blank=True)
    total_amount = models.DecimalField(
        "total net", max_digits=12, decimal_places=2, default=0
    )
    discount_amount = models.DecimalField(
        "remise", max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        db_table = "sale"
        ordering = ["-sale_date", "-id"]
        indexes = [
            models.Index(fields=["sale_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return self.reference


class SaleLine(BaseModel):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    article = models.ForeignKey(
        "inventory.Article", on_delete=models.PROTECT, related_name="sale_lines"
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Prix figé au moment de la vente.
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    # Prix d'achat de l'article au moment de la vente (sert à calculer la marge).
    # Vide pour les ventes d'avant : le rapport utilise alors le prix d'achat actuel.
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = "sale_line"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["sale", "article"], name="unique_sale_article"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="sale_line_qty_positive"
            ),
        ]


class Invoice(BaseModel):
    class Status(models.TextChoices):
        ISSUED = "issued", "Émise"
        PAID = "paid", "Payée"
        CANCELLED = "cancelled", "Annulée"

    number = models.CharField(max_length=30, unique=True)
    sale = models.OneToOneField(
        Sale, on_delete=models.PROTECT, related_name="invoice"
    )
    issue_date = models.DateField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ISSUED
    )

    class Meta:
        db_table = "invoice"
        ordering = ["-issue_date", "-id"]

    def __str__(self):
        return self.number

    @property
    def amount_paid(self):
        return sum((p.amount for p in self.payments.all()), 0)

    @property
    def balance(self):
        return self.total_amount - self.amount_paid


class Payment(BaseModel):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.PROTECT, related_name="payments"
    )
    payment_method = models.ForeignKey(
        PaymentMethod, on_delete=models.PROTECT, related_name="payments"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_at = models.DateTimeField(default=timezone.now)
    transaction_ref = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_payments",
    )

    class Meta:
        db_table = "payment"
        ordering = ["-paid_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            )
        ]
