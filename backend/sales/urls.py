from rest_framework.routers import DefaultRouter

from .views import (
    CustomerViewSet,
    InvoiceViewSet,
    PaymentMethodViewSet,
    PaymentViewSet,
    SaleViewSet,
)

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("payment-methods", PaymentMethodViewSet, basename="payment-method")
router.register("sales", SaleViewSet, basename="sale")
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("payments", PaymentViewSet, basename="payment")

urlpatterns = router.urls
