from django.urls import path

from .views import OverviewView, ReportPdfView, ReportView, ReportXlsxView

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="dashboard-overview"),
    path("report/", ReportView.as_view(), name="dashboard-report"),
    path("report/pdf/", ReportPdfView.as_view(), name="dashboard-report-pdf"),
    path("report/xlsx/", ReportXlsxView.as_view(), name="dashboard-report-xlsx"),
]
