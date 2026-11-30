from django.contrib import admin

from .models import Customer, Invoice, Payment, PaymentMethod, Sale, SaleLine


class SaleLineInline(admin.TabularInline):
    model = SaleLine
    extra = 0


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ["reference", "customer", "sale_type", "status", "total_amount", "sale_date"]
    list_filter = ["status", "sale_type"]
    inlines = [SaleLineInline]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["number", "sale", "total_amount", "status", "issue_date"]
    list_filter = ["status"]


admin.site.register([Customer, PaymentMethod, Payment])
