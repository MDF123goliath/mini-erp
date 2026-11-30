from django.core.management.base import BaseCommand

from sales.services import expire_reservations


class Command(BaseCommand):
    help = "Expire les réservations échues et remet leur stock en vente (à planifier, ex. chaque heure)."

    def handle(self, *args, **options):
        count = expire_reservations()
        self.stdout.write(self.style.SUCCESS(f"{count} réservation(s) expirée(s)."))
