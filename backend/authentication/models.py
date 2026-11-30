from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from core.models import BaseModel

from .constants import Module


class Role(BaseModel):
    """Rôle du personnel (Admin, Magasinier, Vendeur, RH...)."""

    name = models.CharField("nom", max_length=100, unique=True)
    description = models.TextField("description", blank=True)
    is_active = models.BooleanField("actif", default=True)
    # Rôle système (Admin) : ni modifiable ni supprimable, pour ne jamais perdre l'accès.
    is_system = models.BooleanField("rôle système", default=False)

    class Meta:
        db_table = "role"
        ordering = ["name"]

    def __str__(self):
        return self.name


class RoleModulePermission(BaseModel):
    """Droits d'un rôle sur un module (lecture, écriture, suppression)."""

    role = models.ForeignKey(
        Role, on_delete=models.CASCADE, related_name="module_permissions"
    )
    module = models.CharField(max_length=30, choices=Module.choices)
    can_read = models.BooleanField(default=True)
    can_write = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)

    class Meta:
        db_table = "role_module_permission"
        constraints = [
            models.UniqueConstraint(
                fields=["role", "module"], name="unique_role_module"
            )
        ]

    def __str__(self):
        return f"{self.role} -> {self.module}"


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # Un superutilisateur reçoit automatiquement le rôle Admin.
        if extra_fields.get("role") is None:
            from .services import get_admin_role

            extra_fields["role"] = get_admin_role()
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser, BaseModel):
    """Compte de connexion. Les modules visibles dépendent de son rôle."""

    email = models.EmailField("adresse e-mail", unique=True)
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )

    objects = UserManager()
    REQUIRED_FIELDS = ["email"]

    class Meta:
        db_table = "user_account"
        ordering = ["username"]

    def __str__(self):
        return self.username

    @property
    def full_name(self):
        return self.get_full_name() or self.username

    def can_access_app(self):
        """Vrai si le compte peut se connecter (superuser ou rôle actif)."""
        if not self.is_active:
            return False
        return self.is_superuser or (self.role is not None and self.role.is_active)

    def get_module_permissions(self):
        """Retourne {module: {can_read, can_write, can_delete}} pour cet utilisateur."""
        if not self.can_access_app():
            return {}
        if self.is_superuser:
            return {
                module: {"can_read": True, "can_write": True, "can_delete": True}
                for module in Module.values
            }
        return {
            perm.module: {
                "can_read": perm.can_read,
                "can_write": perm.can_write,
                "can_delete": perm.can_delete,
            }
            for perm in self.role.module_permissions.all()
        }

    def has_module_permission(self, module, action="read"):
        """action : 'read', 'write' ou 'delete'."""
        perms = self.get_module_permissions().get(str(module))
        return bool(perms and perms.get(f"can_{action}"))


class LoginAttempt(BaseModel):
    """Suivi des tentatives de connexion échouées par adresse IP."""

    ip_address = models.GenericIPAddressField("adresse IP", unique=True)
    failures = models.PositiveIntegerField("échecs", default=0)
    locked_until = models.DateTimeField("bloqué jusqu'à", null=True, blank=True)

    class Meta:
        db_table = "login_attempt"

    def __str__(self):
        return f"{self.ip_address} ({self.failures})"

