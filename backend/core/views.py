from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response


class ProtectedDestroyMixin:
    """Renvoie 409 (au lieu d'une erreur 500) si l'objet est référencé ailleurs."""

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "detail": "Suppression impossible : cet élément est utilisé "
                    "ailleurs. Désactivez-le plutôt."
                },
                status=status.HTTP_409_CONFLICT,
            )
