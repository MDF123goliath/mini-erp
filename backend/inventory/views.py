from django.db.models import F
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import HasModulePermission
from core.pagination import StandardPagination
from core.views import ProtectedDestroyMixin

from . import services
from .models import (
    Article,
    ArticleSupplier,
    Category,
    Delivery,
    StockMovement,
    Supplier,
)
from .serializers import (
    ArticleSerializer,
    ArticleSupplierSerializer,
    CategorySerializer,
    DeliverySerializer,
    StockAdjustmentSerializer,
    StockMovementSerializer,
    SupplierSerializer,
)
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from .models import PurchaseOrder
from .pdf import render_purchase_order_pdf
from .serializers import PurchaseOrderSerializer, ReceivePurchaseOrderSerializer


class InventoryMixin:
    """Réglages communs : droits du module Articles, pagination ajustable."""

    module_name = "inventory"
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination


class CategoryViewSet(ProtectedDestroyMixin, InventoryMixin, viewsets.ModelViewSet):
    queryset = Category.objects.select_related("parent")
    serializer_class = CategorySerializer
    search_fields = ["name"]
    ordering_fields = ["name"]


class SupplierViewSet(ProtectedDestroyMixin, InventoryMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "contact_name", "email", "phone"]
    ordering_fields = ["name", "created_at"]


class ArticleFilter(filters.FilterSet):
    low_stock = filters.BooleanFilter(method="filter_low_stock")

    class Meta:
        model = Article
        fields = ["category", "is_active"]

    def filter_low_stock(self, queryset, name, value):
        low = queryset.filter(current_stock__lte=F("alert_threshold"))
        return low if value else queryset.exclude(pk__in=low.values("pk"))


class ArticleViewSet(ProtectedDestroyMixin, InventoryMixin, viewsets.ModelViewSet):
    queryset = Article.objects.select_related("category")
    serializer_class = ArticleSerializer
    filterset_class = ArticleFilter
    search_fields = ["sku", "name"]
    ordering_fields = ["sku", "name", "current_stock", "sale_price", "created_at"]

    @extend_schema(request=StockAdjustmentSerializer, responses=ArticleSerializer)
    @action(detail=True, methods=["post"], url_path="adjust-stock")
    def adjust_stock(self, request, pk=None):
        """Ajuste le stock (inventaire, casse...) en écrivant un mouvement."""
        article = self.get_object()
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.adjust_stock(
            article=article,
            quantity=serializer.validated_data["quantity"],
            user=request.user,
            note=serializer.validated_data.get("note", ""),
        )
        article.refresh_from_db()
        return Response(self.get_serializer(article).data)

    @extend_schema(responses=StockMovementSerializer(many=True))
    @action(detail=True, methods=["get"])
    def movements(self, request, pk=None):
        """Historique des mouvements de stock de cet article."""
        article = self.get_object()
        queryset = article.movements.select_related("article", "created_by")
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(
            StockMovementSerializer(page, many=True).data
        )


class ArticleSupplierViewSet(InventoryMixin, viewsets.ModelViewSet):
    queryset = ArticleSupplier.objects.select_related("article", "supplier")
    serializer_class = ArticleSupplierSerializer
    filterset_fields = ["article", "supplier"]


class DeliveryFilter(filters.FilterSet):
    delivery_date_after = filters.DateFilter(field_name="delivery_date", lookup_expr="gte")
    delivery_date_before = filters.DateFilter(field_name="delivery_date", lookup_expr="lte")

    class Meta:
        model = Delivery
        fields = ["status", "supplier"]


class DeliveryViewSet(
    InventoryMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Livraisons : pas de suppression, on annule (statut) une livraison en attente."""

    queryset = Delivery.objects.select_related("supplier", "received_by").prefetch_related(
        "lines__article"
    )
    serializer_class = DeliverySerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = DeliveryFilter
    search_fields = ["reference", "supplier__name"]
    ordering_fields = ["delivery_date", "reference", "created_at"]

    @extend_schema(request=None, responses=DeliverySerializer)
    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        """Réceptionne la livraison et met le stock à jour."""
        delivery = self.get_object()
        services.receive_delivery(delivery.pk, request.user)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=DeliverySerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Annule une livraison en attente."""
        delivery = self.get_object()
        services.cancel_delivery(delivery.pk)
        return Response(self.get_serializer(self.get_object()).data)


class StockMovementViewSet(InventoryMixin, viewsets.ReadOnlyModelViewSet):
    queryset = StockMovement.objects.select_related("article", "created_by")
    serializer_class = StockMovementSerializer
    filterset_fields = ["article", "movement_type"]
    search_fields = ["article__name", "article__sku", "note"]
    ordering_fields = ["created_at"]


class PurchaseOrderFilter(filters.FilterSet):
    order_date_after = filters.DateFilter(field_name="order_date", lookup_expr="gte")
    order_date_before = filters.DateFilter(field_name="order_date", lookup_expr="lte")

    class Meta:
        model = PurchaseOrder
        fields = ["status", "supplier"]


class PurchaseOrderViewSet(
    InventoryMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Bons de commande fournisseurs : réception totale ou partielle, PDF, annulation."""

    queryset = PurchaseOrder.objects.select_related("supplier", "created_by").prefetch_related(
        "lines__article", "deliveries"
    )
    serializer_class = PurchaseOrderSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = PurchaseOrderFilter
    search_fields = ["reference", "supplier__name"]
    ordering_fields = ["order_date", "expected_date", "reference", "created_at"]

    @extend_schema(request=ReceivePurchaseOrderSerializer, responses=PurchaseOrderSerializer)
    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        """Réceptionne tout ou partie de la commande (génère une livraison reçue)."""
        po = self.get_object()
        serializer = ReceivePurchaseOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.receive_purchase_order(
            po.pk,
            request.user,
            lines=serializer.validated_data.get("lines"),
            delivery_date=serializer.validated_data.get("delivery_date"),
            note=serializer.validated_data.get("note", ""),
        )
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=PurchaseOrderSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Annule une commande non encore réceptionnée."""
        po = self.get_object()
        services.cancel_purchase_order(po.pk)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=PurchaseOrderSerializer)
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Clôture une commande partiellement reçue : le reste ne sera pas livré."""
        po = self.get_object()
        services.close_purchase_order(po.pk)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """Télécharge le bon de commande au format PDF."""
        po = self.get_object()
        response = HttpResponse(render_purchase_order_pdf(po), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{po.reference}.pdf"'
        return response