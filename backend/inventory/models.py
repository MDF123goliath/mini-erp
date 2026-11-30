from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.models import BaseModel


class Category(BaseModel):
    name = models.CharField("nom", max_length=100, unique=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )

    class Meta:
        db_table = "category"
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Supplier(BaseModel):
    name = models.CharField("nom", max_length=150)
    contact_name = models.CharField("contact", max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    address = models.TextField("adresse", blank=True)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        db_table = "supplier"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Article(BaseModel):
    sku = models.CharField("référence", max_length=50, unique=True)
    name = models.CharField("nom", max_length=200)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
    )
    unit = models.CharField("unité", max_length=20, default="pièce")
    purchase_price = models.DecimalField(
        "prix d'achat", max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )
    sale_price = models.DecimalField(
        "prix de vente", max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )
    # Modifié uniquement via inventory.services (mouvements de stock).
    current_stock = models.IntegerField("stock actuel", default=0)
    alert_threshold = models.PositiveIntegerField("seuil d'alerte", default=0)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        db_table = "article"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(current_stock__gte=0),
                name="article_stock_not_negative",
            )
        ]

    def __str__(self):
        return f"{self.sku} - {self.name}"

    @property
    def is_low_stock(self):
        return self.current_stock <= self.alert_threshold


class ArticleSupplier(BaseModel):
    """Un article peut être fourni par plusieurs fournisseurs."""

    article = models.ForeignKey(
        Article, on_delete=models.CASCADE, related_name="article_suppliers"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="article_suppliers"
    )
    supplier_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    lead_time_days = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "article_supplier"
        constraints = [
            models.UniqueConstraint(
                fields=["article", "supplier"], name="unique_article_supplier"
            )
        ]


class Delivery(BaseModel):
    """Livraison reçue d'un fournisseur."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        RECEIVED = "received", "Reçue"
        CANCELLED = "cancelled", "Annulée"

    reference = models.CharField(max_length=50, unique=True)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="deliveries"
    )
    delivery_date = models.DateField("date de livraison")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_deliveries",
    )
    purchase_order = models.ForeignKey(
        "PurchaseOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
    )
    note = models.TextField(blank=True)

    class Meta:
        db_table = "delivery"
        ordering = ["-delivery_date", "-id"]
        indexes = [models.Index(fields=["delivery_date"])]
        verbose_name_plural = "deliveries"

    def __str__(self):
        return self.reference


class DeliveryLine(BaseModel):
    delivery = models.ForeignKey(
        Delivery, on_delete=models.CASCADE, related_name="lines"
    )
    article = models.ForeignKey(
        Article, on_delete=models.PROTECT, related_name="delivery_lines"
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta:
        db_table = "delivery_line"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["delivery", "article"], name="unique_delivery_article"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="delivery_line_qty_positive"
            ),
        ]

    @property
    def line_total(self):
        return self.quantity * self.unit_cost


class StockMovement(BaseModel):
    """Journal du stock : source de vérité de toutes les variations."""

    class MovementType(models.TextChoices):
        IN_DELIVERY = "in_delivery", "Livraison reçue"
        OUT_SALE = "out_sale", "Vente"
        ADJUSTMENT = "adjustment", "Ajustement"
        RESERVATION = "reservation", "Réservation"
        RELEASE = "release", "Libération"

    article = models.ForeignKey(
        Article, on_delete=models.PROTECT, related_name="movements"
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity = models.IntegerField(help_text="Signée : positive = entrée, négative = sortie.")
    stock_after = models.IntegerField()
    delivery_line = models.ForeignKey(
        DeliveryLine, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="movements",
    )
    # La liaison avec les lignes de vente (sale_line) sera ajoutée avec le module sales.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    note = models.TextField(blank=True)

    class Meta:
        db_table = "stock_movement"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["article", "created_at"])]


class PurchaseOrder(BaseModel):
    """Bon de commande envoyé à un fournisseur, avec suivi des réceptions."""

    class Status(models.TextChoices):
        ORDERED = "ordered", "Commandée"
        PARTIAL = "partial", "Reçue partiellement"
        RECEIVED = "received", "Reçue"
        CLOSED = "closed", "Clôturée"  # reçue en partie, le reste ne sera pas livré
        CANCELLED = "cancelled", "Annulée"

    reference = models.CharField(max_length=50, unique=True)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    order_date = models.DateField("date de commande")
    expected_date = models.DateField("date prévue", null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ORDERED
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    note = models.TextField(blank=True)

    class Meta:
        db_table = "purchase_order"
        ordering = ["-order_date", "-id"]
        indexes = [models.Index(fields=["order_date"])]

    def __str__(self):
        return self.reference


class PurchaseOrderLine(BaseModel):
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    article = models.ForeignKey(
        Article, on_delete=models.PROTECT, related_name="purchase_order_lines"
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    received_quantity = models.PositiveIntegerField(default=0)
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta:
        db_table = "purchase_order_line"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["purchase_order", "article"], name="unique_po_article"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="po_line_qty_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(received_quantity__gte=0)
                & models.Q(received_quantity__lte=models.F("quantity")),
                name="po_line_received_within_ordered",
            ),
        ]

    @property
    def remaining_quantity(self):
        return self.quantity - self.received_quantity

    @property
    def line_total(self):
        return self.quantity * self.unit_cost
