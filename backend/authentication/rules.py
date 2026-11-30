def user_can_authenticate(user):
    """Règle utilisée par simplejwt (SIMPLE_JWT["USER_AUTHENTICATION_RULE"]).

    Refuse la connexion d'un compte désactivé ou dont le rôle est désactivé.
    """
    return bool(user is not None and user.can_access_app())
