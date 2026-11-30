from django.db.models import Count
from django_filters import rest_framework as filters
from rest_framework import generics, mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from authentication.models import Role
from authentication.permissions import HasModulePermission
from core.exceptions import Conflict
from core.pagination import StandardPagination
from core.views import ProtectedDestroyMixin

from .models import BonusRule, CompanyHoliday, CompanyProfile, WorkSchedule
from .serializers import (
    BonusRuleSerializer,
    CompanyHolidaySerializer,
    CompanyProfileSerializer,
    RoleSerializer,
    WorkScheduleSerializer,
)


class SettingsMixin:
    module_name = "settings"
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination


class WorkScheduleViewSet(
    SettingsMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Les sept jours existent toujours : on les modifie, on ne les crée pas."""

    queryset = WorkSchedule.objects.all()
    serializer_class = WorkScheduleSerializer
    http_method_names = ["get", "patch", "head", "options"]


class HolidayFilter(filters.FilterSet):
    year = filters.NumberFilter(field_name="date", lookup_expr="year")

    class Meta:
        model = CompanyHoliday
        fields = ["year"]


class CompanyHolidayViewSet(SettingsMixin, viewsets.ModelViewSet):
    queryset = CompanyHoliday.objects.all()
    serializer_class = CompanyHolidaySerializer
    filterset_class = HolidayFilter
    ordering_fields = ["date"]


class BonusRuleViewSet(ProtectedDestroyMixin, SettingsMixin, viewsets.ModelViewSet):
    queryset = BonusRule.objects.select_related("role")
    serializer_class = BonusRuleSerializer
    filterset_fields = ["rule_type", "is_active", "role"]
    search_fields = ["name"]


class CompanyProfileView(SettingsMixin, generics.RetrieveUpdateAPIView):
    """Profil de l'entreprise (une seule ligne) : GET pour lire, PATCH pour modifier."""

    serializer_class = CompanyProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]
    pagination_class = None

    def get_object(self):
        return CompanyProfile.get()


class RoleViewSet(ProtectedDestroyMixin, SettingsMixin, viewsets.ModelViewSet):
    """Rôles et droits par module. Le rôle Admin (système) est en lecture seule."""

    queryset = (
        Role.objects.annotate(users_count=Count("users"))
        .prefetch_related("module_permissions")
        .order_by("name")
    )
    serializer_class = RoleSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_fields = ["is_active"]
    search_fields = ["name"]
    ordering_fields = ["name"]

    def _refuse_system_role(self, role):
        if role.is_system:
            raise Conflict(
                "Le rôle Admin est un rôle système : il ne peut être ni modifié ni supprimé."
            )

    def perform_update(self, serializer):
        self._refuse_system_role(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._refuse_system_role(instance)
        instance.delete()
