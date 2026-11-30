from rest_framework.routers import DefaultRouter

from .views import (
    AnnualBonusViewSet,
    AttendanceViewSet,
    EmployeeViewSet,
    LeaveBalanceViewSet,
    LeaveRequestViewSet,
    LeaveTypeViewSet,
    SanctionViewSet,
)

router = DefaultRouter()
router.register("employees", EmployeeViewSet, basename="employee")
router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("sanctions", SanctionViewSet, basename="sanction")
router.register("leave-types", LeaveTypeViewSet, basename="leave-type")
router.register("leave-requests", LeaveRequestViewSet, basename="leave-request")
router.register("leave-balances", LeaveBalanceViewSet, basename="leave-balance")
router.register("bonuses", AnnualBonusViewSet, basename="bonus")

urlpatterns = router.urls
