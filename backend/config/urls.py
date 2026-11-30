"""Routes racine du projet."""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    # Documentation de l'API
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    # Applications
    path("api/auth/", include("authentication.urls")),
    path("api/inventory/", include("inventory.urls")),
    path("api/sales/", include("sales.urls")),
    path("api/hr/", include("hr.urls")),
    path("api/settings/", include("settings_app.urls")),
    path("api/dashboard/", include("dashboard.urls")),
    path("api/audit/", include("audit.urls")),
]
