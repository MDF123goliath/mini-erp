from datetime import date, timedelta

from django.db.models import Exists, OuterRef
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.models import User
from authentication.permissions import HasModulePermission
from core.pagination import StandardPagination
from core.views import ProtectedDestroyMixin
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from .pdf import render_payslip_pdf

from . import services
from .models import (
    AnnualBonus,
    Attendance,
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Sanction,
)
from .serializers import (
    AnnualBonusSerializer,
    AttendanceSerializer,
    AvailableUserSerializer,
    ComputeBonusesSerializer,
    EmployeeSerializer,
    LeaveBalanceSerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
    SanctionSerializer,
)


class HrMixin:
    module_name = "hr"
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination


# ---------------------------------------------------------------------------
# Employés
# ---------------------------------------------------------------------------
class EmployeeFilter(filters.FilterSet):
    current_status = filters.ChoiceFilter(
        choices=[("active", "Actif"), ("suspended", "Mis à pied"), ("dismissed", "Renvoyé")],
        method="filter_current_status",
    )

    class Meta:
        model = Employee
        fields = ["status"]

    def filter_current_status(self, queryset, name, value):
        if value == "dismissed":
            return queryset.filter(status=Employee.Status.DISMISSED)
        queryset = queryset.filter(status=Employee.Status.ACTIVE)
        return queryset.filter(is_suspended=(value == "suspended"))


class EmployeeViewSet(
    HrMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Employés : pas de suppression, un renvoi passe par une sanction."""

    serializer_class = EmployeeSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = EmployeeFilter
    search_fields = ["matricule", "first_name", "last_name"]
    ordering_fields = ["last_name", "hire_date", "matricule"]

    def get_queryset(self):
        today = timezone.localdate()
        suspended = Sanction.objects.filter(
            employee=OuterRef("pk"),
            sanction_type=Sanction.SanctionType.SUSPENSION,
            start_date__lte=today,
            end_date__gte=today,
        )
        return Employee.objects.select_related("user").annotate(is_suspended=Exists(suspended))

    @extend_schema(responses=AvailableUserSerializer(many=True))
    @action(detail=False, methods=["get"], url_path="available-users", pagination_class=None)
    def available_users(self, request):
        """Comptes actifs qui ne sont pas encore rattachés à un employé."""
        users = User.objects.filter(is_active=True, employee__isnull=True).select_related("role")
        return Response(AvailableUserSerializer(users.order_by("username"), many=True).data)
    
    @extend_schema(
        parameters=[
            OpenApiParameter("year", int, description="Année (par défaut : année en cours)"),
            OpenApiParameter("month", int, description="Mois de 1 à 12 (par défaut : mois en cours)"),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    @action(detail=True, methods=["get"])
    def payslip(self, request, pk=None):
        """Télécharge la fiche de paie mensuelle de l'employé au format PDF."""
        employee = self.get_object()
        today = timezone.localdate()
        try:
            year = int(request.query_params.get("year", today.year))
            month = int(request.query_params.get("month", today.month))
        except ValueError:
            raise ValidationError({"month": "Indiquez une année et un mois valides (1 à 12)."})
        if not 2000 <= year <= 2100:
            raise ValidationError({"year": "Indiquez une année entre 2000 et 2100."})

        data = services.compute_payslip(employee, year, month)
        pdf = render_payslip_pdf(employee, data)
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'inline; filename="fiche-paie-{employee.matricule}-{year}-{month:02d}.pdf"'
        )
        return response


# ---------------------------------------------------------------------------
# Présences
# ---------------------------------------------------------------------------
class AttendanceFilter(filters.FilterSet):
    date_after = filters.DateFilter(field_name="date", lookup_expr="gte")
    date_before = filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = Attendance
        fields = ["employee", "date", "status"]


class AttendanceViewSet(HrMixin, viewsets.ModelViewSet):
    queryset = Attendance.objects.select_related("employee")
    serializer_class = AttendanceSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_class = AttendanceFilter
    search_fields = ["employee__first_name", "employee__last_name", "employee__matricule"]
    ordering_fields = ["date", "check_in"]

    @extend_schema(responses=None)
    @action(detail=False, methods=["get"], pagination_class=None)
    def summary(self, request):
        """Synthèse par employé : ?year=2026 (&month=11). Du plus au moins assidu."""
        try:
            year = int(request.query_params["year"])
            month = request.query_params.get("month")
            month = int(month) if month else None
            start = date(year, month or 1, 1)
        except (KeyError, ValueError):
            raise ValidationError({"year": "Indiquez une année (et un mois valide, 1 à 12)."})
        if month:
            end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
        else:
            end = date(year, 12, 31)

        rows = services.attendance_summary(start, end)
        return Response({"start": start, "end": end, "results": rows})


# ---------------------------------------------------------------------------
# Sanctions
# ---------------------------------------------------------------------------
class SanctionViewSet(
    HrMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Les sanctions forment un historique : pas de modification ni de suppression."""

    queryset = Sanction.objects.select_related("employee", "issued_by")
    serializer_class = SanctionSerializer
    filterset_fields = ["employee", "sanction_type"]
    search_fields = ["employee__first_name", "employee__last_name", "employee__matricule", "reason"]
    ordering_fields = ["start_date"]


# ---------------------------------------------------------------------------
# Congés
# ---------------------------------------------------------------------------
class LeaveTypeViewSet(ProtectedDestroyMixin, HrMixin, viewsets.ModelViewSet):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    ordering_fields = ["name"]


class LeaveRequestFilter(filters.FilterSet):
    start_date_after = filters.DateFilter(field_name="start_date", lookup_expr="gte")
    end_date_before = filters.DateFilter(field_name="end_date", lookup_expr="lte")

    class Meta:
        model = LeaveRequest
        fields = ["status", "employee", "leave_type"]


class LeaveRequestViewSet(
    HrMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = LeaveRequest.objects.select_related("employee", "leave_type", "decided_by")
    serializer_class = LeaveRequestSerializer
    filterset_class = LeaveRequestFilter
    search_fields = ["employee__first_name", "employee__last_name", "employee__matricule"]
    ordering_fields = ["start_date", "created_at"]

    @extend_schema(request=None, responses=LeaveRequestSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        leave = self.get_object()
        services.approve_leave(leave.pk, request.user)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=LeaveRequestSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        leave = self.get_object()
        services.reject_leave(leave.pk, request.user)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=LeaveRequestSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        leave = self.get_object()
        services.cancel_leave(leave.pk)
        return Response(self.get_serializer(self.get_object()).data)


class LeaveBalanceViewSet(HrMixin, viewsets.ReadOnlyModelViewSet):
    queryset = LeaveBalance.objects.select_related("employee", "leave_type")
    serializer_class = LeaveBalanceSerializer
    filterset_fields = ["employee", "leave_type", "year"]
    search_fields = ["employee__first_name", "employee__last_name"]


# ---------------------------------------------------------------------------
# Primes annuelles
# ---------------------------------------------------------------------------
class AnnualBonusViewSet(
    HrMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet
):
    queryset = AnnualBonus.objects.select_related("employee", "bonus_rule")
    serializer_class = AnnualBonusSerializer
    filterset_fields = ["year", "status", "employee"]
    search_fields = ["employee__first_name", "employee__last_name", "employee__matricule"]
    ordering_fields = ["amount", "year"]

    @extend_schema(request=ComputeBonusesSerializer, responses=AnnualBonusSerializer(many=True))
    @action(detail=False, methods=["post"], pagination_class=None)
    def compute(self, request):
        """Calcule les primes brouillon de l'année (les primes validées sont conservées)."""
        serializer = ComputeBonusesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        year = serializer.validated_data["year"]
        if year > timezone.localdate().year:
            raise ValidationError({"year": "Impossible de calculer les primes d'une année future."})
        bonuses = services.compute_bonuses(year)
        return Response(AnnualBonusSerializer(bonuses, many=True).data)

    @extend_schema(request=None, responses=AnnualBonusSerializer)
    @action(detail=True, methods=["post"], url_path="validate")
    def validate_bonus(self, request, pk=None):
        bonus = self.get_object()
        services.validate_bonus(bonus.pk)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=None, responses=AnnualBonusSerializer)
    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        bonus = self.get_object()
        services.pay_bonus(bonus.pk)
        return Response(self.get_serializer(self.get_object()).data)
