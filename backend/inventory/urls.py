from rest_framework.routers import DefaultRouter

from .views import (
    ArticleSupplierViewSet,
    ArticleViewSet,
    CategoryViewSet,
    DeliveryViewSet,
    StockMovementViewSet,
    SupplierViewSet,
    PurchaseOrderViewSet
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("articles", ArticleViewSet, basename="article")
router.register("article-suppliers", ArticleSupplierViewSet, basename="article-supplier")
router.register("deliveries", DeliveryViewSet, basename="delivery")
router.register("stock-movements", StockMovementViewSet, basename="stock-movement")
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")

urlpatterns = router.urls
