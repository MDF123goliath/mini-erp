from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Role, RoleModulePermission, User, LoginAttempt


class RoleModulePermissionInline(admin.TabularInline):
    model = RoleModulePermission
    extra = 0


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active"]
    inlines = [RoleModulePermissionInline]


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ["username", "email", "role", "is_active"]
    list_filter = ["role", "is_active", "is_staff"]
    fieldsets = DjangoUserAdmin.fieldsets + (("Rôle ERP", {"fields": ("role",)}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (None, {"fields": ("email", "role")}),
    )


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ["ip_address", "failures", "locked_until", "updated_at"]
    readonly_fields = ["ip_address", "failures", "locked_until", "created_at", "updated_at"]
    search_fields = ["ip_address"]
