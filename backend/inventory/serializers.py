from rest_framework import serializers

from . import services
from .models import (
    Article,
    ArticleSupplier,
    Category,
    Delivery,
    DeliveryLine,
    StockMovement,
    Supplier,PurchaseOrder, PurchaseOrderLine
)


class CategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)

    class Meta:
        model = Category
        fields = ["id", "name", "parent", "parent_name"]

    def validate_parent(self, parent):
        if parent and self.instance and parent.pk == self.instance.pk:
            raise serializers.ValidationError(
                "Une catégorie ne peut pas être son propre parent."
            )
        return parent


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "contact_name", "email", "phone", "address", "is_active"]


class ArticleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Article
        fields = [
            "id",
            "sku",
            "name",
            "description",
            "category",
            "category_name",
            "unit",
            "purchase_price",
            "sale_price",
            "current_stock",
            "alert_threshold",
            "is_low_stock",
            "is_active",
        ]
        # Le stock ne change que par livraison ou ajustement.
        read_only_fields = ["current_stock"]

    def validate_sku(self, value):
        return value.strip().upper()


class ArticleSupplierSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = ArticleSupplier
        fields = [
            "id",
            "article",
            "article_name",
            "supplier",
            "supplier_name",
            "supplier_price",
            "lead_time_days",
        ]


class StockAdjustmentSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(
        help_text="Variation signée : +10 ajoute, -3 retire."
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate_quantity(self, value):
        if value == 0:
            raise serializers.ValidationError("La quantité ne peut pas être nulle.")
        return value


class StockMovementSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    article_sku = serializers.CharField(source="article.sku", read_only=True)
    movement_type_label = serializers.CharField(
        source="get_movement_type_display", read_only=True
    )
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True, default=None
    )

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "article",
            "article_name",
            "article_sku",
            "movement_type",
            "movement_type_label",
            "quantity",
            "stock_after",
            "created_by_name",
            "note",
            "created_at",
        ]


class DeliveryLineSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    article_sku = serializers.CharField(source="article.sku", read_only=True)
    quantity = serializers.IntegerField(min_value=1)
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = DeliveryLine
        fields = [
            "id",
            "article",
            "article_name",
            "article_sku",
            "quantity",
            "unit_cost",
            "line_total",
        ]
        # Sans coût unitaire, le prix d'achat de l'article est utilisé.
        extra_kwargs = {"unit_cost": {"required": False}}


class DeliverySerializer(serializers.ModelSerializer):
    lines = DeliveryLineSerializer(many=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    received_by_name = serializers.CharField(
        source="received_by.full_name", read_only=True, default=None
    )
    total_cost = serializers.SerializerMethodField()

    class Meta:
        model = Delivery
        fields = [
            "id",
            "reference",
            "supplier",
            "supplier_name",
            "delivery_date",
            "status",
            "received_by_name",
            "note",
            "lines",
            "total_cost",
            "created_at",
        ]
        read_only_fields = ["reference", "status"]

    def get_total_cost(self, delivery) -> str:
        total = sum(line.line_total for line in delivery.lines.all())
        return f"{total:.2f}"

    def validate_supplier(self, supplier):
        if not supplier.is_active:
            raise serializers.ValidationError("Ce fournisseur est désactivé.")
        return supplier

    def validate_lines(self, lines):
        if not lines:
            raise serializers.ValidationError("Ajoutez au moins un article.")
        seen = set()
        for line in lines:
            article = line["article"]
            if article.pk in seen:
                raise serializers.ValidationError(
                    f"L'article {article.sku} apparaît plusieurs fois."
                )
            seen.add(article.pk)
            if not article.is_active:
                raise serializers.ValidationError(
                    f"L'article {article.sku} est désactivé."
                )
        return lines

    def create(self, validated_data):
        return services.create_delivery(**validated_data)

    def update(self, instance, validated_data):
        return services.update_delivery(instance, **validated_data)


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    article_sku = serializers.CharField(source="article.sku", read_only=True)
    quantity = serializers.IntegerField(min_value=1)
    remaining_quantity = serializers.IntegerField(read_only=True)
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = PurchaseOrderLine
        fields = [
            "id",
            "article",
            "article_name",
            "article_sku",
            "quantity",
            "received_quantity",
            "remaining_quantity",
            "unit_cost",
            "line_total",
        ]
        read_only_fields = ["received_quantity"]
        extra_kwargs = {"unit_cost": {"required": False}}


class PurchaseOrderDeliverySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Delivery
        fields = ["id", "reference", "delivery_date", "status"]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    lines = PurchaseOrderLineSerializer(many=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True, default=None
    )
    deliveries = PurchaseOrderDeliverySummarySerializer(many=True, read_only=True)
    total_cost = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "reference",
            "supplier",
            "supplier_name",
            "order_date",
            "expected_date",
            "status",
            "created_by_name",
            "note",
            "lines",
            "deliveries",
            "total_cost",
            "created_at",
        ]
        read_only_fields = ["reference", "status"]

    def get_total_cost(self, po) -> str:
        total = sum(line.line_total for line in po.lines.all())
        return f"{total:.2f}"

    def validate_supplier(self, supplier):
        if not supplier.is_active:
            raise serializers.ValidationError("Ce fournisseur est désactivé.")
        return supplier

    def validate_lines(self, lines):
        if not lines:
            raise serializers.ValidationError("Ajoutez au moins un article.")
        seen = set()
        for line in lines:
            article = line["article"]
            if article.pk in seen:
                raise serializers.ValidationError(
                    f"L'article {article.sku} apparaît plusieurs fois."
                )
            seen.add(article.pk)
            if not article.is_active:
                raise serializers.ValidationError(
                    f"L'article {article.sku} est désactivé."
                )
        return lines

    def validate(self, attrs):
        order_date = attrs.get("order_date", getattr(self.instance, "order_date", None))
        expected_date = attrs.get("expected_date", getattr(self.instance, "expected_date", None))
        if order_date and expected_date and expected_date < order_date:
            raise serializers.ValidationError(
                {"expected_date": "La date prévue doit suivre la date de commande."}
            )
        return attrs

    def create(self, validated_data):
        return services.create_purchase_order(
            user=self.context["request"].user, **validated_data
        )

    def update(self, instance, validated_data):
        return services.update_purchase_order(instance, **validated_data)


class ReceiveLineSerializer(serializers.Serializer):
    article = serializers.PrimaryKeyRelatedField(queryset=Article.objects.all())
    quantity = serializers.IntegerField(min_value=1)


class ReceivePurchaseOrderSerializer(serializers.Serializer):
    delivery_date = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)
    lines = ReceiveLineSerializer(many=True, required=False)