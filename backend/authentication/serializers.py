from django.contrib.auth.password_validation import validate_password
from django.db.models import Q
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .constants import Module
from django.utils import timezone
from .models import Role, User, LoginAttempt
from .services import revoke_all_tokens


class RoleSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name"]


class UserSerializer(serializers.ModelSerializer):
    """Représentation d'un utilisateur, avec les modules auxquels il a accès."""

    role = RoleSummarySerializer(read_only=True)
    full_name = serializers.CharField(read_only=True)
    modules = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "is_active",
            "last_login",
            "modules",
        ]

    def get_modules(self, user) -> list:
        permissions = user.get_module_permissions()
        return [
            {
                "key": module.value,
                "label": module.label,
                **permissions[module.value],
            }
            for module in Module
            if permissions.get(module.value, {}).get("can_read")
        ]


def is_active_admin(user):
    return user.is_active and (
        user.is_superuser or (user.role is not None and user.role.is_system and user.role.is_active)
    )


def other_active_admins(user):
    return (
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(role__is_system=True, role__is_active=True))
        .exclude(pk=user.pk)
        .exists()
    )


class UserWriteSerializer(serializers.ModelSerializer):
    """Création / modification d'un compte (réservé au module Configuration)."""

    password = serializers.CharField(
        write_only=True, required=False, style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "password",
        ]

    def validate_password(self, value):
        validate_password(value, self.instance)
        return value

    def validate(self, attrs):
        current = self.instance
        if current is None:
            if not attrs.get("password"):
                raise serializers.ValidationError({"password": "Ce champ est obligatoire."})
            return attrs

        # Protections contre le verrouillage : on ne se coupe pas soi-même l'accès
        # et on garde toujours au moins un administrateur actif.
        request = self.context.get("request")
        if request and current.pk == request.user.pk:
            if attrs.get("is_active") is False:
                raise serializers.ValidationError(
                    {"is_active": "Vous ne pouvez pas désactiver votre propre compte."}
                )
            if "role" in attrs and attrs["role"] != current.role:
                raise serializers.ValidationError(
                    {"role": "Vous ne pouvez pas changer votre propre rôle."}
                )
        new_active = attrs.get("is_active", current.is_active)
        new_role = attrs.get("role", current.role)
        stays_admin = new_active and (
            current.is_superuser or (new_role is not None and new_role.is_system)
        )
        if is_active_admin(current) and not stays_admin and not other_active_admins(current):
            raise serializers.ValidationError("Il doit rester au moins un administrateur actif.")
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
            revoke_all_tokens(instance)
        return instance

    def to_representation(self, instance):
        return UserSerializer(instance, context=self.context).data


class LoginSerializer(TokenObtainPairSerializer):
    """Connexion : renvoie les jetons ainsi que le profil et les modules autorisés."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["role"] = user.role.name if user.role else None
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user, context=self.context).data
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def save(self, **kwargs):
        user = self.context["request"].user
        try:
            token = RefreshToken(self.validated_data["refresh"])
        except TokenError:
            raise serializers.ValidationError({"refresh": "Jeton invalide ou expiré."})
        if str(token["user_id"]) != str(user.pk):
            raise serializers.ValidationError({"refresh": "Jeton invalide."})
        token.blacklist()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        # Toutes les sessions existantes doivent se reconnecter.
        revoke_all_tokens(user)
        return user


class LoginAttemptSerializer(serializers.ModelSerializer):
    is_locked = serializers.SerializerMethodField()
    remaining_seconds = serializers.SerializerMethodField()

    class Meta:
        model = LoginAttempt
        fields = [
            "id",
            "ip_address",
            "failures",
            "locked_until",
            "is_locked",
            "remaining_seconds",
            "updated_at",
        ]

    def get_is_locked(self, obj) -> bool:
        return bool(obj.locked_until and obj.locked_until > timezone.now())

    def get_remaining_seconds(self, obj) -> int:
        if not obj.locked_until:
            return 0
        delta = (obj.locked_until - timezone.now()).total_seconds()
        return max(0, int(delta))