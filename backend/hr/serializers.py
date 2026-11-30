from rest_framework import serializers

from authentication.models import User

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


class EmployeeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    username = serializers.CharField(source="user.username", read_only=True, default=None)
    current_status = serializers.SerializerMethodField()
    matricule = serializers.CharField(max_length=30, required=False, allow_blank=True)

    class Meta:
        model = Employee
        fields = [
            "id",
            "matricule",
            "first_name",
            "last_name",
            "full_name",
            "user",
            "username",
            "phone",
            "address",
            "hire_date",
            "base_salary",
            "status",
            "current_status",
            "dismissal_date",
        ]
        # Le statut ne change que par une sanction (renvoi).
        read_only_fields = ["status", "dismissal_date"]

    def get_current_status(self, employee) -> str:
        if employee.status == Employee.Status.DISMISSED:
            return "dismissed"
        return "suspended" if getattr(employee, "is_suspended", False) else "active"

    def validate_matricule(self, value):
        if value:
            queryset = Employee.objects.filter(matricule=value)
            if self.instance:
                if value != self.instance.matricule:
                    raise serializers.ValidationError("Le matricule ne peut pas être modifié.")
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError("Ce matricule existe déjà.")
        return value

    def create(self, validated_data):
        return services.create_employee(**validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("matricule", None)
        return super().update(instance, validated_data)


class AvailableUserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "role_name"]


class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    matricule = serializers.CharField(source="employee.matricule", read_only=True)
    status = serializers.ChoiceField(choices=Attendance.Status.choices, required=False)

    class Meta:
        model = Attendance
        fields = [
            "id",
            "employee",
            "employee_name",
            "matricule",
            "date",
            "check_in",
            "check_out",
            "status",
            "late_minutes",
            "note",
        ]
        read_only_fields = ["late_minutes"]

    def validate(self, attrs):
        instance = self.instance
        pick = lambda name: attrs[name] if name in attrs else getattr(instance, name, None)  # noqa: E731
        employee = pick("employee")
        if instance and employee != instance.employee:
            raise serializers.ValidationError({"employee": "L'employé ne peut pas être changé."})
        status, late = services.resolve_attendance(
            employee, pick("date"), pick("check_in"), pick("check_out"), attrs.get("status"),
        )
        attrs["status"] = status
        attrs["late_minutes"] = late
        return attrs


class SanctionSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    matricule = serializers.CharField(source="employee.matricule", read_only=True)
    sanction_type_label = serializers.CharField(
        source="get_sanction_type_display", read_only=True
    )
    issued_by_name = serializers.CharField(source="issued_by.full_name", read_only=True)

    class Meta:
        model = Sanction
        fields = [
            "id",
            "employee",
            "employee_name",
            "matricule",
            "sanction_type",
            "sanction_type_label",
            "reason",
            "start_date",
            "end_date",
            "issued_by_name",
        ]

    def create(self, validated_data):
        return services.issue_sanction(
            issued_by=self.context["request"].user,
            employee=validated_data["employee"],
            sanction_type=validated_data["sanction_type"],
            reason=validated_data["reason"],
            start_date=validated_data["start_date"],
            end_date=validated_data.get("end_date"),
        )


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = ["id", "name", "is_paid", "days_per_year"]


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    matricule = serializers.CharField(source="employee.matricule", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    decided_by_name = serializers.CharField(
        source="decided_by.full_name", read_only=True, default=None
    )

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "matricule",
            "leave_type",
            "leave_type_name",
            "start_date",
            "end_date",
            "days_count",
            "status",
            "reason",
            "decided_by_name",
            "decided_at",
        ]
        read_only_fields = ["days_count", "status", "decided_at"]

    def create(self, validated_data):
        return services.create_leave_request(**validated_data)


class LeaveBalanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    remaining_days = serializers.DecimalField(max_digits=5, decimal_places=1, read_only=True)

    class Meta:
        model = LeaveBalance
        fields = [
            "id",
            "employee",
            "employee_name",
            "leave_type",
            "leave_type_name",
            "year",
            "entitled_days",
            "used_days",
            "remaining_days",
        ]


class AnnualBonusSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    matricule = serializers.CharField(source="employee.matricule", read_only=True)
    rule_name = serializers.CharField(source="bonus_rule.name", read_only=True, default=None)

    class Meta:
        model = AnnualBonus
        fields = [
            "id",
            "employee",
            "employee_name",
            "matricule",
            "year",
            "bonus_rule",
            "rule_name",
            "amount",
            "computed_details",
            "status",
            "paid_at",
        ]


class ComputeBonusesSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100)
