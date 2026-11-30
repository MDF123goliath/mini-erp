"""Requête HTTP en cours, accessible depuis les signaux Django.

Les signaux ne reçoivent pas la requête : le middleware la garde dans une variable
de contexte. L'utilisateur est lu au moment de l'écriture du journal, car avec JWT
il n'est connu qu'après l'authentification faite par Django REST Framework (qui
l'ajoute alors à la requête Django d'origine).
"""
from contextvars import ContextVar

from authentication.services import get_client_ip

_current_request = ContextVar("audit_request", default=None)


class AuditContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            _current_request.reset(token)


def current_actor():
    """(utilisateur ou None, nom affiché, adresse IP ou None) pour la requête en cours."""
    request = _current_request.get()
    if request is None:
        return None, "Système", None
    user = getattr(request, "user", None)
    ip = get_client_ip(request)
    if user is not None and user.is_authenticated:
        return user, user.full_name, ip
    return None, "Système", ip
