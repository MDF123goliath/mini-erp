"""Logique métier de l'authentification (rôles par défaut, révocation des jetons)."""
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from .constants import Module
from .models import Role, RoleModulePermission
from datetime import timedelta
import math

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import LoginAttempt

import logging

logger = logging.getLogger(__name__)

FULL = {"can_read": True, "can_write": True, "can_delete": True}
READ_WRITE = {"can_read": True, "can_write": True, "can_delete": False}
READ_ONLY = {"can_read": True, "can_write": False, "can_delete": False}

DEFAULT_ROLES = {
    "Admin": {
        "description": "Accès complet à tous les modules.",
        "permissions": {module: FULL for module in Module.values},
    },
    "Magasinier": {
        "description": "Gère les articles, les fournisseurs et les livraisons.",
        "permissions": {
            Module.INVENTORY.value: READ_WRITE,
            Module.DASHBOARD.value: READ_ONLY,
        },
    },
    "Vendeur": {
        "description": "Enregistre les ventes et les réservations.",
        "permissions": {
            Module.SALES.value: READ_WRITE,
            Module.INVENTORY.value: READ_ONLY,
            Module.DASHBOARD.value: READ_ONLY,
        },
    },
    "RH": {
        "description": "Gère le personnel : présences, sanctions, congés, primes.",
        "permissions": {
            Module.HR.value: FULL,
            Module.DASHBOARD.value: READ_ONLY,
        },
    },
}


def ensure_role(name, description, permissions, is_system=False):
    """Crée (ou met à jour) un rôle et ses droits par module."""
    role, _ = Role.objects.get_or_create(
        name=name, defaults={"description": description, "is_system": is_system}
    )
    if is_system and not role.is_system:
        role.is_system = True
        role.save(update_fields=["is_system", "updated_at"])
    for module, flags in permissions.items():
        RoleModulePermission.objects.update_or_create(
            role=role, module=module, defaults=flags
        )
    return role


def get_admin_role():
    spec = DEFAULT_ROLES["Admin"]
    return ensure_role("Admin", spec["description"], spec["permissions"], is_system=True)


def seed_default_roles():
    """Crée les rôles par défaut. Retourne {nom: Role}."""
    return {
        name: ensure_role(
            name, spec["description"], spec["permissions"], is_system=(name == "Admin")
        )
        for name, spec in DEFAULT_ROLES.items()
    }


def revoke_all_tokens(user):
    """Invalide tous les jetons de rafraîchissement d'un utilisateur."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def get_client_ip(request):
    """Récupère l'adresse IP du client.

    N'utiliser HTTP_X_FORWARDED_FOR que si TRUST_PROXY_HEADERS=True
    (derrière un reverse proxy de confiance qui écrase cet en-tête),
    sinon un client malveillant pourrait usurper son IP.
    """
    if getattr(settings, "TRUST_PROXY_HEADERS", False):
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or "0.0.0.0"


def _max_attempts():
    return getattr(settings, "LOGIN_MAX_ATTEMPTS", 3)


def _lockout_duration():
    minutes = getattr(settings, "LOGIN_LOCKOUT_MINUTES", 15)
    return timedelta(minutes=minutes)


def _get_or_create_locked(ip_address):
    try:
        with transaction.atomic():
            LoginAttempt.objects.get_or_create(ip_address=ip_address)
    except IntegrityError:
        pass
    return LoginAttempt.objects.select_for_update().get(ip_address=ip_address)


def get_lock_status(ip_address, now=None):
    """Retourne {locked, remaining_seconds, attempts_left} pour une IP."""
    now = now or timezone.now()
    attempt = LoginAttempt.objects.filter(ip_address=ip_address).first()
    if not attempt:
        return {"locked": False, "remaining_seconds": 0, "attempts_left": _max_attempts()}

    if attempt.locked_until and attempt.locked_until > now:
        remaining = math.ceil((attempt.locked_until - now).total_seconds())
        return {"locked": True, "remaining_seconds": remaining, "attempts_left": 0}

    # Blocage expiré : considéré comme débloqué
    failures = 0 if attempt.locked_until else attempt.failures
    return {
        "locked": False,
        "remaining_seconds": 0,
        "attempts_left": max(_max_attempts() - failures, 0),
    }


@transaction.atomic
def record_failed_login(ip_address, now=None):
    """Incrémente les échecs pour cette IP et bloque au 3e échec."""
    now = now or timezone.now()
    attempt = _get_or_create_locked(ip_address)

    if attempt.locked_until and attempt.locked_until <= now:
        attempt.failures = 0
        attempt.locked_until = None

    attempt.failures += 1
    max_attempts = _max_attempts()

    if attempt.failures >= max_attempts:
        attempt.locked_until = now + _lockout_duration()
        attempt.save(update_fields=["failures", "locked_until", "updated_at"])
        logger.warning("Blocage de connexion (3 échecs) pour l'IP %s", ip_address)
        remaining = math.ceil((attempt.locked_until - now).total_seconds())
        return {"locked": True, "remaining_seconds": remaining, "attempts_left": 0}

    attempt.save(update_fields=["failures", "locked_until", "updated_at"])
    
    return {
        "locked": False,
        "remaining_seconds": 0,
        "attempts_left": max_attempts - attempt.failures,
    }


@transaction.atomic
def reset_login_attempts(ip_address):
    """Réinitialise le compteur après une connexion réussie."""
    LoginAttempt.objects.filter(ip_address=ip_address).delete()