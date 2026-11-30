import pytest
from audit.models import AuditLog
from rest_framework_simplejwt.tokens import RefreshToken


@pytest.fixture
def admin_user(create_user):
    return create_user("awa", role="Admin", first_name="Awa", last_name="Ndiaye")


@pytest.fixture
def admin_client(api_client, admin_user):
    """Client authentifié par un vrai jeton JWT, comme dans l'application."""
    token = RefreshToken.for_user(admin_user).access_token
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    AuditLog.objects.all().delete()  # la préparation du test (rôles, compte) n'est pas ce qu'on mesure
    return api_client
