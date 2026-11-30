from django.http import HttpResponse
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import HasModulePermission
from core.pagination import StandardPagination
from core.views import ProtectedDestroyMixin

from . import services
from .models import Customer, Invoice, Payment, PaymentMethod, Sale
from .pdf import render_invoice_pdf
from .serializers import (
    CustomerSerializer,
    InvoiceSerializer,
    PaymentMethodSerializer,
    PaymentSerializer,
    SaleSerializer,
)


class SalesMixin:
    module_name = "sales"
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination


class CustomerViewSet(ProtectedDestroyMixin, SalesMixin, viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    search_fields = ["name", "email", "phone"]
    ordering_fields = ["name", "created_at"]


class PaymentMethodViewSet(ProtectedDestroyMixin, SalesMixin, viewsets.ModelViewSet):
    queryset = PaymentMethod.objects.all()
    serializer_class = PaymentMethodSerializer
    filterset_fields = ["is_active"]
    ordering_fields = ["name"]


class SaleFilter(filters.FilterSet):
    sale_date_after = filters.DateFilter(field_name="sale_date", lookup_expr="date__gte")
    sale_date_before = filters.DateFilter(field_name="sale_date", lookup_expr="date__lte")

    class Meta:
        model = Sale
        fields = ["status", "sale_type", "customer"]


class SaleViewSet(
    SalesMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Ventes et réservations. Pas de modification ni de suppression : on annule."""

    queryset = (
        Sale.objects.select_related("customer", "seller", "invoice")
        .prefetch_related("lines__article", "invoice__payments__payment_method")
    )
    serializer_class = SaleSerializer
    filterset_class = SaleFilter
    search_fields = ["reference", "customer__name", "invoice__number"]
    ordering_fields = ["sale_date", "reference", "total_amount"]

    @extend_schema(request=None, responses=SaleSerializer)
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """Confirme une réservation : elle devient une vente facturée."""
        sale = self.get_object()
        services.confirm_reservation(sale.pk)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=SaleSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Annule la vente ou la réservation et remet le stock."""
        sale = self.get_object()
        services.cancel_sale(sale.pk)
        return Response(self.get_serializer(self.get_object()).data)


class InvoiceFilter(filters.FilterSet):
    issue_date_after = filters.DateFilter(field_name="issue_date", lookup_expr="gte")
    issue_date_before = filters.DateFilter(field_name="issue_date", lookup_expr="lte")

    class Meta:
        model = Invoice
        fields = ["status"]


class InvoiceViewSet(SalesMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Invoice.objects.select_related("sale", "sale__customer").prefetch_related(
        "payments__payment_method"
    )
    serializer_class = InvoiceSerializer
    filterset_class = InvoiceFilter
    search_fields = ["number", "sale__reference", "sale__customer__name"]
    ordering_fields = ["issue_date", "number", "total_amount"]

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """Télécharge la facture au format PDF."""
        invoice = self.get_object()
        response = HttpResponse(render_invoice_pdf(invoice), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{invoice.number}.pdf"'
        return response


class PaymentViewSet(
    SalesMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Paiements : on les enregistre, on ne les modifie pas."""

    queryset = Payment.objects.select_related("invoice", "payment_method", "recorded_by")
    serializer_class = PaymentSerializer
    filterset_fields = ["invoice", "payment_method"]
    ordering_fields = ["paid_at"]
