from django.contrib import admin

from .models import (
    AnnualBonus,
    Attendance,
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Sanction,
)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ["matricule", "last_name", "first_name", "hire_date", "status"]
    search_fields = ["matricule", "first_name", "last_name"]
    list_filter = ["status"]


admin.site.register([Attendance, Sanction, LeaveType, LeaveRequest, LeaveBalance, AnnualBonus])
