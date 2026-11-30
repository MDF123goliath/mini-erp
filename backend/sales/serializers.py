from django.utils import timezone
from rest_framework import serializers

from . import services
from .models import Customer, Invoice, Payment, PaymentMethod, Sale, SaleLine


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "email", "phone", "address"]


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = ["id", "name", "is_active"]


class PaymentSerializer(serializers.ModelSerializer):
    payment_method_name = serializers.CharField(source="payment_method.name", read_only=True)
    recorded_by_name = serializers.CharField(
        source="recorded_by.full_name", read_only=True, default=None
    )
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "invoice",
            "invoice_number",
            "payment_method",
            "payment_method_name",
            "amount",
            "paid_at",
            "transaction_ref",
            "recorded_by_name",
        ]
        read_only_fields = ["paid_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant doit être positif.")
        return value

    def validate_payment_method(self, method):
        if not method.is_active:
            raise serializers.ValidationError("Ce moyen de paiement est désactivé.")
        return method

    def create(self, validated_data):
        return services.record_payment(
            invoice_id=validated_data["invoice"].pk,
            payment_method=validated_data["payment_method"],
            amount=validated_data["amount"],
            transaction_ref=validated_data.get("transaction_ref", ""),
            user=self.context["request"].user,
        )


class SaleLineSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    article_sku = serializers.CharField(source="article.sku", read_only=True)
    quantity = serializers.IntegerField(min_value=1)

    class Meta:
        model = SaleLine
        fields = [
            "id",
            "article",
            "article_name",
            "article_sku",
            "quantity",
            "unit_price",
            "line_total",
        ]
        # Le prix vient de l'article au moment de la vente : le client ne le choisit pas.
        read_only_fields = ["unit_price", "line_total"]


class SaleSerializer(serializers.ModelSerializer):
    lines = SaleLineSerializer(many=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True, default=None)
    seller_name = serializers.CharField(source="seller.full_name", read_only=True)
    invoice = serializers.SerializerMethodField()

    class Meta:
        model = Sale
        fields = [
            "id",
            "reference",
            "customer",
            "customer_name",
            "seller_name",
            "sale_type",
            "status",
            "sale_date",
            "reservation_expiry",
            "discount_amount",
            "total_amount",
            "lines",
            "invoice",
        ]
        read_only_fields = ["reference", "status", "sale_date", "total_amount"]

    def get_invoice(self, sale) -> dict | None:
        invoice = getattr(sale, "invoice", None)
        if invoice is None:
            return None
        return {
            "id": invoice.pk,
            "number": invoice.number,
            "status": invoice.status,
            "total_amount": str(invoice.total_amount),
            "amount_paid": str(invoice.amount_paid),
            "balance": str(invoice.balance),
            "payments": PaymentSerializer(
                invoice.payments.all(), many=True, context=self.context
            ).data,
        }

    def validate_discount_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("La remise ne peut pas être négative.")
        return value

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
                raise serializers.ValidationError(f"L'article {article.sku} est désactivé.")
        return lines

    def validate(self, attrs):
        if attrs["sale_type"] == Sale.SaleType.RESERVATION:
            expiry = attrs.get("reservation_expiry")
            if expiry is None:
                raise serializers.ValidationError(
                    {"reservation_expiry": "Indiquez la date limite de la réservation."}
                )
            if expiry <= timezone.now():
                raise serializers.ValidationError(
                    {"reservation_expiry": "La date limite doit être dans le futur."}
                )
        else:
            attrs["reservation_expiry"] = None
        return attrs

    def create(self, validated_data):
        return services.create_sale(seller=self.context["request"].user, **validated_data)


class InvoiceSerializer(serializers.ModelSerializer):
    sale_reference = serializers.CharField(source="sale.reference", read_only=True)
    customer_name = serializers.CharField(source="sale.customer.name", read_only=True, default=None)
    amount_paid = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "sale",
            "sale_reference",
            "customer_name",
            "issue_date",
            "subtotal",
            "tax_amount",
            "total_amount",
            "amount_paid",
            "balance",
            "status",
            "payments",
        ]
