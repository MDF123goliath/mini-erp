from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BonusRuleViewSet,
    CompanyHolidayViewSet,
    CompanyProfileView,
    RoleViewSet,
    WorkScheduleViewSet,
)

router = DefaultRouter()
router.register("schedule", WorkScheduleViewSet, basename="work-schedule")
router.register("holidays", CompanyHolidayViewSet, basename="company-holiday")
router.register("bonus-rules", BonusRuleViewSet, basename="bonus-rule")
router.register("roles", RoleViewSet, basename="role")

urlpatterns = [path("company/", CompanyProfileView.as_view(), name="company")] + router.urls
