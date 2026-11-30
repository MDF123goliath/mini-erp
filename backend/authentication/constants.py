from django.db import models


class Module(models.TextChoices):
    """Modules de l'ERP auxquels un rôle peut donner accès."""

    INVENTORY = "inventory", "Articles"
    SALES = "sales", "Ventes"
    HR = "hr", "Personnel"
    SETTINGS = "settings", "Configuration"
    DASHBOARD = "dashboard", "Tableau de bord"
