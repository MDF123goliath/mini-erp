from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from authentication.permissions import HasModulePermission
from core.pagination import StandardPagination

from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="timestamp", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="timestamp", lookup_expr="date__lte")

    class Meta:
        model = AuditLog
        fields = ["action", "model_label", "actor", "object_id"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Journal d'audit : lecture seule, réservé aux rôles qui voient la Configuration."""

    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    module_name = "settings"
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination
    filterset_class = AuditLogFilter
    search_fields = ["object_repr", "actor_name"]
    ordering_fields = ["timestamp"]
