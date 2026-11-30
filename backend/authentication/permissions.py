from rest_framework.permissions import BasePermission


class HasModulePermission(BasePermission):
    """Vérifie les droits du rôle sur le module déclaré par la vue.

    Utilisation :

        class ArticleViewSet(ModelViewSet):
            module_name = "inventory"
            permission_classes = [IsAuthenticated, HasModulePermission]

    GET/HEAD/OPTIONS -> lecture, POST/PUT/PATCH -> écriture, DELETE -> suppression.
    Sans module_name, l'accès est refusé (sécurité par défaut).
    """

    message = "Votre rôle ne donne pas accès à cette ressource."

    ACTIONS = {
        "GET": "read",
        "HEAD": "read",
        "OPTIONS": "read",
        "POST": "write",
        "PUT": "write",
        "PATCH": "write",
        "DELETE": "delete",
    }

    def has_permission(self, request, view):
        module = getattr(view, "module_name", None)
        user = request.user
        if module is None or not user or not user.is_authenticated:
            return False
        action = self.ACTIONS.get(request.method, "write")
        return user.has_module_permission(module, action)
