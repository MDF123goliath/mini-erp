from rest_framework.exceptions import APIException


class Conflict(APIException):
    """409 : l'opération est impossible dans l'état actuel de la ressource."""

    status_code = 409
    default_detail = "Opération impossible dans l'état actuel."
    default_code = "conflict"
