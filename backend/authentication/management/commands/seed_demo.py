import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from authentication.models import User
from authentication.services import seed_default_roles

DEMO_USERS = [
    # (username, prénom, nom, rôle)
    ("admin", "Awa", "Admin", "Admin"),
    ("magasinier", "Marc", "Stock", "Magasinier"),
    ("vendeur", "Vanessa", "Vente", "Vendeur"),
    ("rh", "Rachel", "Personnel", "RH"),
]


class Command(BaseCommand):
    help = "Crée les rôles par défaut et des comptes de démonstration (développement)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Autorise la commande quand DEBUG est désactivé.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Commande réservée au développement (utilisez --force pour passer outre)."
            )

        password = os.getenv("DEMO_PASSWORD", "ChangeMe123!")
        roles = seed_default_roles()
        self.stdout.write(f"Rôles prêts : {', '.join(roles)}")

        for username, first_name, last_name, role_name in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@mini-erp.local",
                    "first_name": first_name,
                    "last_name": last_name,
                    "role": roles[role_name],
                    "is_staff": role_name == "Admin",
                    "is_superuser": role_name == "Admin",
                },
            )
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
            state = "créé" if created else "déjà présent"
            self.stdout.write(f"  {username} ({role_name}) : {state}")

        self.stdout.write(self.style.SUCCESS("Données de démonstration prêtes."))
