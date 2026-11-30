from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.sample_data import SampleDataBuilder
from hr.models import (
    AnnualBonus, Attendance, Employee, LeaveBalance, LeaveRequest, Sanction,
)
from inventory.models import (
    Article, ArticleSupplier, Category, Delivery, DeliveryLine, StockMovement, Supplier,
)
from sales.models import Customer, Invoice, Payment, Sale, SaleLine
from settings_app.models import BonusRule, CompanyHoliday

# Du plus dépendant au moins dépendant (les clés étrangères protègent contre une suppression dans le désordre).
BUSINESS_MODELS = [
    Payment, Invoice, SaleLine, Sale, Customer,
    StockMovement, DeliveryLine, Delivery, ArticleSupplier, Article, Supplier, Category,
    AnnualBonus, LeaveBalance, LeaveRequest, Sanction, Attendance, Employee,
    BonusRule, CompanyHoliday,
]


class Command(BaseCommand):
    help = (
        "Génère un jeu de données de démonstration réaliste (articles, livraisons, ventes, factures, "
        "paiements, employés, présences, congés, sanctions, primes) sur deux années d'historique."
    )

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Supprime d'abord les données métier existantes.")
        parser.add_argument("--yes", action="store_true", help="Ne demande pas de confirmation pour --reset.")
        parser.add_argument("--scale", type=float, default=1.0, help="Volume de ventes (1 = normal, 0.5 = moitié).")
        parser.add_argument("--seed", type=int, default=42, help="Graine du tirage aléatoire (même graine = mêmes données).")
        parser.add_argument("--force", action="store_true", help="Autorise la commande quand DEBUG est désactivé.")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Commande réservée au développement (utilisez --force pour passer outre).")

        has_data = any(model.objects.exists() for model in (Article, Sale, Employee))
        if has_data and not options["reset"]:
            raise CommandError(
                "Des données existent déjà. Relancez avec --reset pour les remplacer "
                "(les comptes utilisateurs et les rôles sont conservés)."
            )
        if has_data and not options["yes"]:
            answer = input("Supprimer les articles, ventes, employés... existants puis régénérer ? [o/N] ")
            if answer.strip().lower() not in ("o", "oui", "y", "yes"):
                raise CommandError("Annulé.")

        with transaction.atomic():
            if has_data:
                for model in BUSINESS_MODELS:
                    model.objects.all().delete()
                self.stdout.write("Données métier supprimées.")
            stats = SampleDataBuilder(
                seed=options["seed"], scale=options["scale"], log=self.stdout.write
            ).run()

        self.stdout.write(self.style.SUCCESS("\nDonnées de démonstration créées :"))
        for label, count in stats.items():
            self.stdout.write(f"  {count:>5}  {label}")
        self.stdout.write(
            "\nComptes : admin, magasinier, vendeur, rh (mot de passe : DEMO_PASSWORD, "
            "ChangeMe123! par défaut)."
        )
