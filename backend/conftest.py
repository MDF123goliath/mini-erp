"""Fixtures pytest partagées par toutes les applications."""
import pytest
from rest_framework.test import APIClient

from authentication.models import User
from authentication.services import seed_default_roles

PASSWORD = "S3cret-Passw0rd!"


@pytest.fixture
def password():
    return PASSWORD


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def roles(db):
    """Les quatre rôles par défaut (Admin, Magasinier, Vendeur, RH)."""
    return seed_default_roles()


@pytest.fixture
def create_user(db, roles):
    """Fabrique d'utilisateurs : create_user("alice", role="Vendeur")."""

    def _create(username="alice", role="Vendeur", **extra):
        return User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password=PASSWORD,
            role=roles[role] if role else None,
            **extra,
        )

    return _create
