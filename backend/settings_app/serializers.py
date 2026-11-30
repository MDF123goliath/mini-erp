from django.db import transaction
from rest_framework import serializers

from authentication.constants import Module
from authentication.models import Role, RoleModulePermission

from .models import BonusRule, CompanyHoliday, CompanyProfile, WorkSchedule


class WorkScheduleSerializer(serializers.ModelSerializer):
    weekday_label = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = WorkSchedule
        fields = [
            "id",
            "weekday",
            "weekday_label",
            "is_working_day",
            "start_time",
            "end_time",
            "late_tolerance_min",
        ]
        read_only_fields = ["weekday"]

    def validate(self, attrs):
        current = self.instance
        get = lambda name: attrs.get(name, getattr(current, name, None))  # noqa: E731
        if get("is_working_day"):
            start, end = get("start_time"), get("end_time")
            if start is None or end is None:
                raise serializers.ValidationError(
                    "Un jour ouvré doit avoir une heure de début et de fin."
                )
            if end <= start:
                raise serializers.ValidationError(
                    {"end_time": "L'heure de fin doit être après l'heure de début."}
                )
        else:
            attrs["start_time"] = None
            attrs["end_time"] = None
        return attrs


class CompanyHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyHoliday
        fields = ["id", "date", "label"]


class BonusRuleSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    rule_type_label = serializers.CharField(source="get_rule_type_display", read_only=True)

    class Meta:
        model = BonusRule
        fields = [
            "id",
            "name",
            "rule_type",
            "rule_type_label",
            "value",
            "min_attendance_pct",
            "min_seniority_months",
            "role",
            "role_name",
            "is_active",
        ]


class CompanyProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyProfile
        fields = ["name", "address", "phone", "email", "tax_rate"]


class RolePermissionSerializer(serializers.Serializer):
    module = serializers.ChoiceField(choices=Module.choices)
    can_read = serializers.BooleanField(default=False)
    can_write = serializers.BooleanField(default=False)
    can_delete = serializers.BooleanField(default=False)


class RoleSerializer(serializers.ModelSerializer):
    """Rôle et matrice de droits. En lecture, les cinq modules sont toujours présents."""

    permissions = RolePermissionSerializer(many=True)
    users_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Role
        fields = [
            "id", "name", "description", "is_active", "is_system", "users_count", "permissions",
        ]
        read_only_fields = ["is_system"]

    def validate_permissions(self, permissions):
        seen = set()
        for item in permissions:
            module = item["module"]
            if module in seen:
                raise serializers.ValidationError(f"Le module « {module} » apparaît deux fois.")
            seen.add(module)
            if (item["can_write"] or item["can_delete"]) and not item["can_read"]:
                label = Module(module).label
                raise serializers.ValidationError(
                    f"{label} : l'écriture et la suppression supposent la lecture."
                )
        return permissions

    def to_representation(self, role):
        data = {
            "id": role.pk,
            "name": role.name,
            "description": role.description,
            "is_active": role.is_active,
            "is_system": role.is_system,
            "users_count": getattr(role, "users_count", role.users.count()),
        }
        granted = {p.module: p for p in role.module_permissions.all()}
        data["permissions"] = [
            {
                "module": module.value,
                "label": module.label,
                "can_read": bool(granted.get(module.value) and granted[module.value].can_read),
                "can_write": bool(granted.get(module.value) and granted[module.value].can_write),
                "can_delete": bool(granted.get(module.value) and granted[module.value].can_delete),
            }
            for module in Module
        ]
        return data

    def _save_permissions(self, role, permissions):
        role.module_permissions.all().delete()
        RoleModulePermission.objects.bulk_create(
            RoleModulePermission(
                role=role, module=item["module"], can_read=True,
                can_write=item["can_write"], can_delete=item["can_delete"],
            )
            for item in permissions
            if item["can_read"]
        )

    @transaction.atomic
    def create(self, validated_data):
        permissions = validated_data.pop("permissions")
        role = Role.objects.create(**validated_data)
        self._save_permissions(role, permissions)
        return role

    @transaction.atomic
    def update(self, instance, validated_data):
        permissions = validated_data.pop("permissions", None)
        instance = super().update(instance, validated_data)
        if permissions is not None:
            self._save_permissions(instance, permissions)
        return instance
