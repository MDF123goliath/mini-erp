from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.permissions import HasModulePermission

from . import report, services
from .pdf import render_report_pdf
from .xlsx import render_report_xlsx
from .serializers import ReportPeriodSerializer


class OverviewView(APIView):
    """Vue d'ensemble de l'année : totaux, ventes et livraisons par mois, indicateurs.

    L'accès au tableau de bord ne suffit pas : chaque bloc exige aussi la lecture du
    module d'où viennent les données (Articles, Ventes, Personnel). Un bloc non autorisé
    vaut `null`, et `access` indique ce qui est visible.
    """

    module_name = "dashboard"
    permission_classes = [IsAuthenticated, HasModulePermission]

    @extend_schema(
        parameters=[OpenApiParameter("year", int, description="Année (par défaut : l'année en cours)")],
        responses=OpenApiTypes.OBJECT,
    )
    def get(self, request):
        raw = request.query_params.get("year")
        try:
            year = int(raw) if raw else timezone.localdate().year
        except ValueError:
            year = 0
        if not 2000 <= year <= 2100:
            raise ValidationError({"year": "Indiquez une année entre 2000 et 2100."})
        return Response(services.overview(request.user, year))


class ReportView(APIView):
    """Rapport de gestion d'une période : marges, clients, créances, stock valorisé, achats.

    Même règle que la vue d'ensemble : le droit sur le tableau de bord ne suffit pas, chaque bloc
    exige la lecture du module d'origine (Ventes ou Articles) ; un bloc non autorisé vaut `null`.
    """

    module_name = "dashboard"
    permission_classes = [IsAuthenticated, HasModulePermission]

    def _report(self, request):
        query = ReportPeriodSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return report.management_report(request.user, **query.validated_data)

    @extend_schema(
        parameters=[
            OpenApiParameter("date_from", OpenApiTypes.DATE, description="Début (par défaut : 1er janvier)"),
            OpenApiParameter("date_to", OpenApiTypes.DATE, description="Fin (par défaut : aujourd'hui)"),
        ],
        responses=OpenApiTypes.OBJECT,
    )
    def get(self, request):
        return Response(self._report(request))


class ReportPdfView(ReportView):
    """Le même rapport au format PDF."""

    @extend_schema(
        parameters=[
            OpenApiParameter("date_from", OpenApiTypes.DATE),
            OpenApiParameter("date_to", OpenApiTypes.DATE),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request):
        data = self._report(request)
        response = HttpResponse(render_report_pdf(data), content_type="application/pdf")
        name = f"rapport-{data['period']['from']}_{data['period']['to']}.pdf"
        response["Content-Disposition"] = f'inline; filename="{name}"'
        return response


class ReportXlsxView(ReportView):
    """Le même rapport au format Excel."""

    @extend_schema(
        parameters=[
            OpenApiParameter("date_from", OpenApiTypes.DATE),
            OpenApiParameter("date_to", OpenApiTypes.DATE),
        ],
        responses={(200, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"): OpenApiTypes.BINARY},
    )
    def get(self, request):
        data = self._report(request)
        response = HttpResponse(
            render_report_xlsx(data),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        name = f"rapport-{data['period']['from']}_{data['period']['to']}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response

