from django.contrib import admin

from .models import (
    Article,
    ArticleSupplier,
    Category,
    Delivery,
    DeliveryLine,
    StockMovement,
    Supplier,
)


class DeliveryLineInline(admin.TabularInline):
    model = DeliveryLine
    extra = 0


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ["reference", "supplier", "delivery_date", "status"]
    list_filter = ["status"]
    inlines = [DeliveryLineInline]


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "category", "current_stock", "alert_threshold", "is_active"]
    search_fields = ["sku", "name"]
    readonly_fields = ["current_stock"]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ["created_at", "article", "movement_type", "quantity", "stock_after"]
    list_filter = ["movement_type"]


admin.site.register([Category, Supplier, ArticleSupplier])
