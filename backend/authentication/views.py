from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from core.pagination import StandardPagination
from .constants import Module
from .models import User, LoginAttempt
from .permissions import HasModulePermission
from .serializers import (
    ChangePasswordSerializer,
    LoginAttemptSerializer,
    LoginSerializer,
    LogoutSerializer,
    UserSerializer,
    UserWriteSerializer,
)
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from django.utils import timezone
from django_filters import rest_framework as filters

from .services import get_client_ip, get_lock_status, record_failed_login, reset_login_attempts


class LogoutView(generics.GenericAPIView):
    """POST : invalide le jeton de rafraîchissement fourni."""

    serializer_class = LogoutSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveAPIView):
    """GET : profil de l'utilisateur connecté et modules autorisés."""

    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(generics.GenericAPIView):
    """POST : change le mot de passe et révoque tous les jetons existants."""

    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Mot de passe modifié. Veuillez vous reconnecter."}
        )


class UserViewSet(viewsets.ModelViewSet):
    """Gestion des comptes : réservée aux rôles ayant des droits sur Configuration."""

    module_name = Module.SETTINGS.value
    permission_classes = [IsAuthenticated, HasModulePermission]
    queryset = User.objects.select_related("role").order_by("username")
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined"]

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return UserSerializer
        return UserWriteSerializer
    

def _locked_response(remaining_seconds):
    return Response(
        {
            "detail": "Trop de tentatives de connexion ont échoué. Connexion temporairement bloquée.",
            "locked": True,
            "retry_after": remaining_seconds,
            "attempts_left": 0,
        },
        status=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(remaining_seconds)},
    )


class LoginStatusView(APIView):
    """GET : indique si l'adresse IP courante est bloquée."""

    permission_classes = [AllowAny]

    def get(self, request):
        ip = get_client_ip(request)
        return Response(get_lock_status(ip))


class LoginView(TokenObtainPairView):
    """POST : identifiant + mot de passe -> access, refresh, profil, modules."""

    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        ip = get_client_ip(request)
        lock = get_lock_status(ip)
        if lock["locked"]:
            return _locked_response(lock["remaining_seconds"])

        try:
            response = super().post(request, *args, **kwargs)
        except AuthenticationFailed as exc:
            state = record_failed_login(ip)
            if state["locked"]:
                return _locked_response(state["remaining_seconds"])
            return Response(
                {
                    "detail": str(exc.detail),
                    "locked": False,
                    "attempts_left": state["attempts_left"],
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        reset_login_attempts(ip)
        return response


class LoginAttemptFilter(filters.FilterSet):
    locked = filters.BooleanFilter(method="filter_locked")

    class Meta:
        model = LoginAttempt
        fields = []

    def filter_locked(self, queryset, name, value):
        now = timezone.now()
        if value:
            return queryset.filter(locked_until__gt=now)
        return queryset


class LoginAttemptViewSet(viewsets.ReadOnlyModelViewSet):
    """Consultation et déblocage des IP bloquées (module Configuration)."""

    module_name = Module.SETTINGS.value
    permission_classes = [IsAuthenticated, HasModulePermission]
    pagination_class = StandardPagination
    queryset = LoginAttempt.objects.order_by("-locked_until", "-updated_at")
    serializer_class = LoginAttemptSerializer
    filterset_class = LoginAttemptFilter
    search_fields = ["ip_address"]
    ordering_fields = ["updated_at", "locked_until", "failures", "ip_address"]

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    def unlock(self, request, pk=None):
        """Débloque immédiatement une adresse IP et remet ses échecs à zéro."""
        attempt = self.get_object()
        attempt.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)