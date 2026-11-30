"""Jeu de données de démonstration réaliste, créé en passant par les vraies règles de gestion.

Tout passe par les services des modules (livraisons réceptionnées, ventes, paiements, congés,
sanctions, primes) : le stock, les factures et les soldes restent cohérents. Les dates sont ensuite
reculées dans le passé pour obtenir deux années d'historique (l'année précédente et l'année en cours).
Le tirage est reproductible (graine fixe).
"""
import random
from collections import defaultdict
from io import StringIO
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.core.management import call_command
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from authentication.models import User
from authentication.services import seed_default_roles
from core.exceptions import Conflict
from hr import services as hr_services
from hr.models import (
    AnnualBonus, Attendance, Employee, LeaveBalance, LeaveRequest, LeaveType, Sanction,
)
from inventory import services as inventory_services
from inventory.models import (
    Article, ArticleSupplier, Category, Delivery, DeliveryLine, StockMovement, Supplier,
)
from sales import services as sales_services
from sales.models import Customer, Invoice, Payment, PaymentMethod, Sale, SaleLine
from settings_app.models import BonusRule, CompanyHoliday, CompanyProfile
from settings_app.services import schedule_by_weekday, working_days

CENTS = Decimal("0.01")

CATEGORIES = [
    ("papeterie", "Papeterie", None),
    ("stylos", "Stylos et marqueurs", "papeterie"),
    ("cahiers", "Cahiers et carnets", "papeterie"),
    ("classement", "Classement et archivage", "papeterie"),
    ("bureau", "Fournitures de bureau", None),
    ("informatique", "Informatique et accessoires", None),
    ("mobilier", "Mobilier de bureau", None),
]

# clé, nom, contact, téléphone, e-mail, actif
SUPPLIERS = [
    ("papier", "Grossiste Papeterie Centrale", "Mme Laurent", "600100200", "commandes@papeterie-centrale.example", True),
    ("bureau", "Bureau Plus Distribution", "M. Moreau", "600100300", "ventes@bureauplus.example", True),
    ("tech", "TechImport SARL", "M. Petrov", "600100400", "pro@techimport.example", True),
    ("mobilier", "Mobilier Pro", "Mme Rossi", "600100500", "contact@mobilierpro.example", True),
    ("nord", "Fournitures du Nord", "M. Bernard", "600100600", "info@fournitures-nord.example", False),
]

# référence, nom, catégorie, unité, prix d'achat, prix de vente, seuil d'alerte, popularité (0-10), fournisseur
ARTICLES = [
    ("STY-001", "Stylo bille bleu", "stylos", "pièce", 100, 150, 40, 10, "papier"),
    ("STY-002", "Stylo bille noir", "stylos", "pièce", 100, 150, 40, 8, "papier"),
    ("STY-003", "Stylo bille rouge", "stylos", "pièce", 100, 150, 20, 3, "papier"),
    ("STY-004", "Surligneur jaune", "stylos", "pièce", 180, 300, 20, 4, "papier"),
    ("STY-005", "Marqueur permanent noir", "stylos", "pièce", 250, 400, 15, 3, "papier"),
    ("STY-006", "Crayon HB (boîte de 12)", "stylos", "boîte", 600, 900, 10, 4, "papier"),
    ("CAH-001", "Cahier 96 pages", "cahiers", "pièce", 300, 500, 30, 9, "papier"),
    ("CAH-002", "Cahier 192 pages", "cahiers", "pièce", 500, 800, 25, 7, "papier"),
    ("CAH-003", "Carnet de notes A6", "cahiers", "pièce", 400, 700, 15, 4, "papier"),
    ("CAH-004", "Bloc-notes A5", "cahiers", "pièce", 350, 600, 15, 5, "papier"),
    ("CLA-001", "Classeur A4 4 anneaux", "classement", "pièce", 900, 1500, 15, 5, "papier"),
    ("CLA-002", "Chemises cartonnées (lot de 50)", "classement", "lot", 1500, 2500, 10, 4, "papier"),
    ("CLA-003", "Pochettes plastiques (lot de 100)", "classement", "lot", 1800, 3000, 8, 3, "papier"),
    ("BUR-001", "Ramette papier A4 80 g", "bureau", "ramette", 2800, 3800, 25, 10, "bureau"),
    ("BUR-002", "Agrafeuse de bureau", "bureau", "pièce", 1800, 3000, 8, 3, "bureau"),
    ("BUR-003", "Agrafes (boîte de 1000)", "bureau", "boîte", 300, 500, 15, 4, "bureau"),
    ("BUR-004", "Perforatrice 2 trous", "bureau", "pièce", 2200, 3500, 6, 2, "bureau"),
    ("BUR-005", "Ruban adhésif transparent", "bureau", "pièce", 250, 400, 20, 5, "bureau"),
    ("BUR-006", "Ciseaux de bureau", "bureau", "pièce", 600, 1000, 10, 3, "bureau"),
    ("BUR-007", "Colle en bâton", "bureau", "pièce", 200, 350, 20, 5, "bureau"),
    ("BUR-008", "Calculatrice de bureau", "bureau", "pièce", 3500, 5500, 6, 3, "bureau"),
    ("INF-001", "Clé USB 32 Go", "informatique", "pièce", 3000, 4800, 10, 4, "tech"),
    ("INF-002", "Souris sans fil", "informatique", "pièce", 3500, 5500, 8, 3, "tech"),
    ("INF-003", "Clavier USB", "informatique", "pièce", 4500, 7000, 6, 2, "tech"),
    ("INF-004", "Câble USB-C 1 m", "informatique", "pièce", 1200, 2000, 12, 4, "tech"),
    ("INF-005", "Cartouche d'encre noire", "informatique", "pièce", 9000, 13500, 5, 3, "tech"),
    ("MOB-001", "Lampe de bureau LED", "mobilier", "pièce", 6000, 9500, 4, 2, "mobilier"),
    ("MOB-002", "Fauteuil de bureau pivotant", "mobilier", "pièce", 45000, 69000, 3, 1, "mobilier"),
]
DISCONTINUED = ("INF-099", "Cartouche modèle X (arrêtée)", "informatique", "pièce", 8000, 12000, 0, 0, "tech")

CUSTOMERS = [
    ("Boutique Soleil", "600200101"), ("Lycée Moderne", "600200102"), ("Cabinet Lambert & Fils", "600200103"),
    ("Association Horizon", "600200104"), ("Imprimerie du Centre", "600200105"), ("Pharmacie Centrale", "600200106"),
    ("École Les Palmiers", "600200107"), ("Atelier Couture Nadia", "600200108"), ("Cybercafé Connect", "600200109"),
    ("Garage Auto Plus", "600200110"), ("Librairie du Port", "600200111"), ("Mairie annexe", "600200112"),
]

# prénom, nom, ancienneté (jours avant le début de l'historique, négatif = embauché après),
# salaire, profil de présence, compte de démonstration lié
EMPLOYEES = [
    ("Awa", "Admin", 1500, 450000, "assidu", "admin"),
    ("Rachel", "Personnel", 1200, 300000, "assidu", "rh"),
    ("Marc", "Stock", 700, 220000, "moyen", "magasinier"),
    ("Vanessa", "Vente", 500, 200000, "assidu", "vendeur"),
    ("Alice", "Durand", 400, 180000, "assidu", None),
    ("Paul", "Martin", 250, 170000, "moyen", None),
    ("Nadia", "Bensaid", 150, 160000, "moyen", None),
    ("Samuel", "Okafor", 60, 150000, "irregulier", None),
    ("Sophie", "Lambert", -40, 150000, "assidu", None),
    ("Karim", "Diallo", -120, 140000, "irregulier", None),
    ("Léa", "Moreau", -200, 140000, "moyen", None),
    ("Hugo", "Bernard", -90, 135000, "irregulier", None),  # sera renvoyé
]
DISMISSED = "Hugo Bernard"
ATTENDANCE_PROFILES = {  # probabilité d'absence, de retard
    "assidu": (0.015, 0.05),
    "moyen": (0.06, 0.15),
    "irregulier": (0.20, 0.30),
}
SEASONALITY = {1: 1.0, 2: 0.9, 3: 1.0, 4: 0.95, 5: 1.0, 6: 1.0, 7: 0.8, 8: 1.0, 9: 1.5, 10: 1.2, 11: 1.0, 12: 1.4}
HOLIDAYS = [(1, 1, "Jour de l'An"), (5, 1, "Fête du travail"), (12, 25, "Noël")]


def _money(value):
    return Decimal(value).quantize(CENTS, rounding=ROUND_HALF_UP)


class SampleDataBuilder:
    def __init__(self, seed=42, scale=1.0, today=None, log=print):
        self.rng = random.Random(seed)
        self.scale = scale
        self.today = today or timezone.localdate()
        self.log = log
        self.start = date(self.today.year - 1, 1, 1)
        self.now = timezone.now()
        self.meta = {}
        self.stats = defaultdict(int)

    # ------------------------------------------------------------------ utilitaires
    def at(self, day, hour=None, minute=None):
        hour = self.rng.randint(8, 17) if hour is None else hour
        minute = self.rng.randint(0, 59) if minute is None else minute
        when = timezone.make_aware(datetime.combine(day, time(hour, minute)))
        return min(when, self.now)

    def _last_movement_id(self):
        return StockMovement.objects.order_by("-id").values_list("id", flat=True).first() or 0

    # ------------------------------------------------------------------ orchestration
    @transaction.atomic
    def run(self):
        self.log("Comptes et rôles…")
        self.accounts()
        self.log("Entreprise et jours fériés…")
        self.company()
        self.log("Catalogue, fournisseurs et clients…")
        self.catalog()
        self.log("Équipe, congés et sanctions…")
        self.team()
        self.log("Livraisons et ventes (deux années d'historique)…")
        self.operations()
        self.log("Présences…")
        self.attendance()
        self.log("Primes annuelles…")
        self.bonuses()
        return dict(self.stats)

    # ------------------------------------------------------------------ comptes, entreprise
    def accounts(self):
        call_command("seed_demo", force=True, stdout=StringIO())
        self.roles = seed_default_roles()
        self.users = {u.username: u for u in User.objects.all()}

    def company(self):
        profile = CompanyProfile.get()
        if profile.name == "Mini-ERP":
            profile.name = "Papeterie Soleil"
            profile.address = "12 avenue du Commerce"
            profile.phone = "600000000"
            profile.email = "contact@papeterie-soleil.example"
            profile.save()
        for year in (self.start.year, self.today.year):
            for month, day, label in HOLIDAYS:
                CompanyHoliday.objects.get_or_create(date=date(year, month, day), defaults={"label": label})
        self.stats["jours fériés"] = CompanyHoliday.objects.count()

    # ------------------------------------------------------------------ catalogue
    def catalog(self):
        categories = {}
        for key, name, parent in CATEGORIES:
            categories[key] = Category.objects.create(name=name, parent=categories.get(parent))
        suppliers = {}
        for key, name, contact, phone, email, active in SUPPLIERS:
            suppliers[key] = Supplier.objects.create(
                name=name, contact_name=contact, phone=phone, email=email, is_active=active,
                address="Zone industrielle, entrepôt n° " + str(self.rng.randint(1, 40)),
            )
        for sku, name, cat, unit, buy, sell, threshold, pop, supplier in ARTICLES + [DISCONTINUED]:
            active = sku != DISCONTINUED[0]
            article = Article.objects.create(
                sku=sku, name=name, category=categories[cat], unit=unit, purchase_price=buy,
                sale_price=sell, alert_threshold=threshold, is_active=active,
            )
            ArticleSupplier.objects.create(
                article=article, supplier=suppliers[supplier],
                supplier_price=buy, lead_time_days=self.rng.randint(2, 10),
            )
            if active and self.rng.random() < 0.3:  # un second fournisseur, un peu plus cher
                ArticleSupplier.objects.create(
                    article=article, supplier=suppliers["nord"], supplier_price=_money(buy * Decimal("1.08")),
                    lead_time_days=self.rng.randint(5, 15),
                )
            self.meta[sku] = {
                "pop": pop, "level": pop * 3 + 4, "target": pop * 7 + 12, "supplier": supplier,
            }
        self.suppliers = suppliers
        self.customers = [Customer.objects.create(name=n, phone=p, address="Quartier commercial") for n, p in CUSTOMERS]
        self.methods = list(PaymentMethod.objects.filter(is_active=True))
        self.method_weights = {"Espèces": 50, "Mobile money": 30, "Carte bancaire": 15, "Virement": 5}
        self.stats.update(
            catégories=len(categories), fournisseurs=len(suppliers), articles=len(ARTICLES) + 1, clients=len(CUSTOMERS)
        )

    # ------------------------------------------------------------------ équipe
    def team(self):
        base = self.start
        self.employees = []
        self.profiles = {}
        for first, last, seniority, salary, profile, username in EMPLOYEES:
            employee = hr_services.create_employee(
                first_name=first, last_name=last, hire_date=base - timedelta(days=seniority),
                base_salary=salary, phone=f"6{self.rng.randint(10000000, 99999999)}",
                user=self.users.get(username) if username else None,
            )
            self.employees.append(employee)
            self.profiles[employee.pk] = profile
        self.stats["employés"] = len(self.employees)

        rules = [
            ("Prime d'assiduité", "fixed", 60000, 92, 0, None),
            ("Treizième mois", "percent_salary", 100, 85, 12, None),
            ("Prime de performance (vendeurs)", "attendance_based", 90000, None, 6, self.roles["Vendeur"]),
        ]
        for name, kind, value, pct, months, role in rules:
            BonusRule.objects.create(
                name=name, rule_type=kind, value=value, min_attendance_pct=pct,
                min_seniority_months=months, role=role,
            )
        self._leaves()
        self._sanctions()

    def _leaves(self):
        paid = LeaveType.objects.get(name="Congé payé")
        sick = LeaveType.objects.get(name="Congé maladie")
        admin, rh = self.users["admin"], self.users["rh"]
        reasons = ["Vacances", "Raisons familiales", "Repos", "Déménagement", "Démarches administratives"]

        for employee in self.employees:
            if employee.full_name == DISMISSED:
                continue
            for _ in range(self.rng.choice([1, 2, 2, 3])):
                for _attempt in range(8):
                    span = self.rng.choice([1, 2, 3, 5, 5, 10])
                    low = max(employee.hire_date, self.start)
                    high = self.today - timedelta(days=30)
                    if low + timedelta(days=span * 2) >= high:
                        break
                    start = low + timedelta(days=self.rng.randint(0, (high - low).days - span * 2))
                    days = working_days(start, start + timedelta(days=span * 2 + 4))[:span]
                    if not days:
                        continue
                    kind = sick if self.rng.random() < 0.25 else paid
                    try:
                        leave = hr_services.create_leave_request(
                            employee=employee, leave_type=kind, start_date=days[0], end_date=days[-1],
                            reason="Arrêt maladie" if kind == sick else self.rng.choice(reasons),
                        )
                        approver = rh if employee.user_id == admin.pk else admin
                        hr_services.approve_leave(leave.pk, approver)
                        self.stats["congés approuvés"] += 1
                        break
                    except (ValidationError, Conflict):
                        continue

        # Demandes récentes : en attente, refusée, annulée (dates futures, donc sans effet sur les présences).
        monday = self.today + timedelta(days=(7 - self.today.weekday()) % 7 + 14)
        future = [e for e in self.employees if e.full_name != DISMISSED][4:9]
        for index, employee in enumerate(future):
            start = monday + timedelta(days=7 * index)
            days = working_days(start, start + timedelta(days=6))[:3]
            try:
                leave = hr_services.create_leave_request(
                    employee=employee, leave_type=paid, start_date=days[0], end_date=days[-1], reason="Vacances",
                )
            except (ValidationError, Conflict):
                continue
            if index == 3:
                hr_services.reject_leave(leave.pk, admin)
            elif index == 4:
                hr_services.cancel_leave(leave.pk)
            self.stats["demandes de congé récentes"] += 1

    def _sanctions(self):
        rh = self.users["rh"]
        by_name = {e.full_name: e for e in self.employees}
        reasons = ["Retards répétés", "Absence non justifiée", "Non-respect des consignes", "Erreur de caisse"]

        def issue(employee, kind, days_ago, length=None, reason=None):
            start = max(self.today - timedelta(days=days_ago), employee.hire_date)
            end = start + timedelta(days=length) if length else None
            hr_services.issue_sanction(
                employee=employee, issued_by=rh, sanction_type=kind,
                reason=reason or self.rng.choice(reasons), start_date=start, end_date=end,
            )
            self.stats["sanctions"] += 1

        for name, count in [("Samuel Okafor", 2), ("Karim Diallo", 2), ("Hugo Bernard", 2), ("Paul Martin", 1), ("Nadia Bensaid", 1)]:
            for _ in range(count):
                issue(by_name[name], "warning", self.rng.randint(40, 500))
        for _attempt in range(6):  # mise à pied de trois jours, en évitant les congés approuvés
            try:
                issue(by_name["Samuel Okafor"], "suspension", self.rng.randint(60, 200), length=2, reason="Retards répétés malgré deux avertissements")
                break
            except (Conflict, ValidationError):
                continue
        issue(by_name[DISMISSED], "dismissal", 120, reason="Absences injustifiées répétées")

    # ------------------------------------------------------------------ livraisons et ventes
    def operations(self):
        months = [(y, m) for y in (self.start.year, self.today.year) for m in range(1, 13) if (y, m) <= (self.today.year, self.today.month)]
        magasinier = self.users["magasinier"]
        for year, month in months:
            last = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
            for first_day, last_day in ((1, 15), (16, last)):
                days = [date(year, month, d) for d in range(first_day, last_day + 1) if date(year, month, d) <= self.today]
                if not days:
                    continue
                self.restock(days[min(1, len(days) - 1)], magasinier)
                sales = round(14 * SEASONALITY[month] * self.rng.uniform(0.85, 1.15) * self.scale * (len(days) / 30))
                for _ in range(sales):
                    self.one_sale(self.rng.choice(days))
        self.finish_operations(magasinier)

    def restock(self, day, user):
        """Commande aux fournisseurs ce qui est passé sous le niveau de réapprovisionnement."""
        per_supplier = defaultdict(list)
        for article in Article.objects.filter(is_active=True):
            meta = self.meta[article.sku]
            if article.current_stock <= meta["level"]:
                per_supplier[meta["supplier"]].append((article, meta["target"] - article.current_stock))
        for key, lines in per_supplier.items():
            self.deliver(self.suppliers[key], day, lines, user)

    def deliver(self, supplier, day, lines, user, receive=True):
        last = self._last_movement_id()
        delivery = inventory_services.create_delivery(
            supplier=supplier, delivery_date=day, note="",
            lines=[{"article": a, "quantity": q, "unit_cost": a.purchase_price} for a, q in lines],
        )
        if receive:
            inventory_services.receive_delivery(delivery.pk, user)
            StockMovement.objects.filter(id__gt=last).update(created_at=self.at(day, 9, 0))
            self.stats["livraisons reçues"] += 1
        return delivery

    def _pick_lines(self):
        pool = list(Article.objects.filter(is_active=True, current_stock__gt=0))
        if not pool:
            return []
        weights = [self.meta[a.sku]["pop"] + 0.5 for a in pool]
        wanted = self.rng.choices([1, 2, 3, 4], [35, 35, 20, 10])[0]
        chosen = {}
        for _ in range(wanted * 4):
            article = self.rng.choices(pool, weights)[0]
            chosen.setdefault(article.pk, article)
            if len(chosen) == wanted:
                break
        lines = []
        for article in chosen.values():
            ceiling = 8 if article.sale_price < 2000 else 3 if article.sale_price < 10000 else 1
            quantity = min(self.rng.randint(1, ceiling), article.current_stock)
            lines.append({"article": article, "quantity": quantity})
        return lines

    def one_sale(self, day):
        lines = self._pick_lines()
        if not lines:
            return
        when = self.at(day)
        seller = self.users["vendeur"] if self.rng.random() < 0.8 else self.users["admin"]
        customer = self.rng.choice(self.customers) if self.rng.random() < 0.6 else None
        subtotal = sum(l["article"].sale_price * l["quantity"] for l in lines)
        discount = _money(subtotal * Decimal("0.05")) if self.rng.random() < 0.12 else 0
        last = self._last_movement_id()

        if self.rng.random() < 0.07:
            sale = self._reservation(seller, customer, lines, discount, when)
        else:
            sale = sales_services.create_sale(
                seller=seller, sale_type=Sale.SaleType.PURCHASE, lines=lines, customer=customer, discount_amount=discount,
            )
            roll = self.rng.random()
            if roll < 0.06:
                sales_services.cancel_sale(sale.pk)
            else:
                self._settle(sale, seller, roll, when)
        self._backdate(sale, when, last)
        self.stats["ventes"] += 1

    def _forced_sale(self, outcome, days_ago):
        """Une vente récente dont l'issue est imposée : expired, cancelled, partial, unpaid ou paid."""
        lines = self._pick_lines()
        if not lines:
            return
        when = self.at(self.today - timedelta(days=days_ago))
        seller, last = self.users["vendeur"], self._last_movement_id()
        customer = self.rng.choice(self.customers)
        if outcome == "expired":
            sale = sales_services.create_sale(
                seller=seller, sale_type=Sale.SaleType.RESERVATION, lines=lines, customer=customer,
                reservation_expiry=when + timedelta(days=3),
            )
            sales_services.expire_reservations()
        else:
            sale = sales_services.create_sale(
                seller=seller, sale_type=Sale.SaleType.PURCHASE, lines=lines, customer=customer,
            )
            if outcome == "cancelled":
                sales_services.cancel_sale(sale.pk)
            elif outcome == "partial":
                self._settle(sale, seller, 0.8, when)
            elif outcome == "paid":
                self._settle(sale, seller, 0.0, when)
        self._backdate(sale, when, last)
        self.stats["ventes"] += 1

    def _reservation(self, seller, customer, lines, discount, when):
        outcome = self.rng.choices(["confirmed", "cancelled", "expired"], [60, 15, 25])[0]
        expiry = self.now + timedelta(days=7)
        if outcome == "expired" and when + timedelta(days=3) < self.now:
            expiry = when + timedelta(days=3)
        sale = sales_services.create_sale(
            seller=seller, sale_type=Sale.SaleType.RESERVATION, lines=lines, customer=customer,
            discount_amount=discount, reservation_expiry=expiry,
        )
        if expiry < self.now:
            sales_services.expire_reservations()
        elif outcome == "cancelled":
            sales_services.cancel_sale(sale.pk)
        else:
            sales_services.confirm_reservation(sale.pk)
            self._settle(sale, seller, self.rng.random() * 0.8, when)
        return sale

    def _settle(self, sale, seller, roll, when):
        """Encaisse tout, une partie, ou rien (selon le tirage).

        Plus la vente est ancienne, plus elle a de chances d'être soldée : seules les ventes
        récentes restent volontiers à encaisser, comme dans une vraie entreprise.
        """
        age = (self.now - when).days
        if age > 90 and self.rng.random() < 0.97:
            roll = 0.0  # les factures anciennes sont presque toutes soldées (quelques retards de paiement)
        elif age > 45:
            roll *= 0.8
        invoice = Invoice.objects.get(sale=sale)
        weights = [self.method_weights[m.name] for m in self.methods]
        method = self.rng.choices(self.methods, weights)[0]
        if roll < 0.72:
            amount = invoice.total_amount
        elif roll < 0.87:
            amount = _money(invoice.total_amount * Decimal(str(self.rng.choice([0.3, 0.5, 0.7]))))
        else:
            return
        if amount <= 0:
            return
        payment = sales_services.record_payment(
            invoice_id=invoice.pk, payment_method=method, amount=amount, user=seller,
            transaction_ref=f"RECU-{self.rng.randint(10000, 99999)}" if method.name != "Espèces" else "",
        )
        Payment.objects.filter(pk=payment.pk).update(
            paid_at=min(when + timedelta(days=self.rng.randint(0, 5)), self.now)
        )

    def _backdate(self, sale, when, last_movement_id):
        """Recule la vente, sa facture et ses mouvements de stock à la date voulue."""
        sale.refresh_from_db()
        old_ref, new_ref = sale.reference, f"VTE-{when.year}-{sale.pk:06d}"
        fields = {"sale_date": when, "created_at": when, "reference": new_ref}
        if sale.reservation_expiry:
            fields["reservation_expiry"] = when + timedelta(days=7)
        Sale.objects.filter(pk=sale.pk).update(**fields)
        moves = list(StockMovement.objects.filter(id__gt=last_movement_id))
        for move in moves:
            move.created_at = when
            move.note = move.note.replace(old_ref, new_ref)
        StockMovement.objects.bulk_update(moves, ["created_at", "note"])
        invoice = Invoice.objects.filter(sale_id=sale.pk).first()
        if invoice:
            Invoice.objects.filter(pk=invoice.pk).update(
                issue_date=when.date(), number=f"FAC-{when.year}-{invoice.pk:06d}", created_at=when
            )

    def finish_operations(self, magasinier):
        # Livraisons en attente, une livraison annulée et des réservations encore ouvertes.
        papier, bureau = self.suppliers["papier"], self.suppliers["bureau"]
        stock = {a.sku: a for a in Article.objects.filter(is_active=True)}
        self.deliver(papier, self.today, [(stock["CAH-001"], 150), (stock["STY-001"], 300)], magasinier, receive=False)
        self.deliver(bureau, self.today + timedelta(days=3), [(stock["BUR-001"], 60), (stock["BUR-005"], 80)], magasinier, receive=False)
        cancelled = self.deliver(bureau, self.today - timedelta(days=20), [(stock["MOB-001"], 5)], magasinier, receive=False)
        inventory_services.cancel_delivery(cancelled.pk)
        self.stats["livraisons en attente ou annulées"] = 3

        # Situations à montrer à coup sûr, quel que soit le volume généré.
        for outcome, days_ago in [("expired", 12), ("cancelled", 6), ("partial", 8), ("unpaid", 3), ("paid", 2)]:
            self._forced_sale(outcome, days_ago)

        for _ in range(4):
            lines = self._pick_lines()
            if lines:
                sale = sales_services.create_sale(
                    seller=self.users["vendeur"], sale_type=Sale.SaleType.RESERVATION, lines=lines,
                    customer=self.rng.choice(self.customers), reservation_expiry=self.now + timedelta(days=self.rng.randint(2, 10)),
                )
                self.stats["réservations ouvertes"] += 1
        # Quelques articles proches de la rupture (inventaire) pour montrer l'alerte « stock bas ».
        for article in Article.objects.filter(is_active=True, alert_threshold__gt=5).order_by("-alert_threshold")[:3]:
            target = max(article.alert_threshold - 2, 0)
            if article.current_stock > target:
                inventory_services.adjust_stock(
                    article=article, quantity=target - article.current_stock, user=magasinier, note="Inventaire : écart constaté",
                )

    # ------------------------------------------------------------------ présences
    def attendance(self):
        schedule = schedule_by_weekday()
        yesterday = self.today - timedelta(days=1)
        occupied = set(Attendance.objects.values_list("employee_id", "date"))
        suspended = set()
        for sanction in Sanction.objects.filter(sanction_type=Sanction.SanctionType.SUSPENSION):
            day = sanction.start_date
            while day <= sanction.end_date:
                suspended.add((sanction.employee_id, day))
                day += timedelta(days=1)

        rows = []
        for employee in Employee.objects.all():
            p_absent, p_late = ATTENDANCE_PROFILES[self.profiles[employee.pk]]
            last = min(yesterday, employee.dismissal_date or yesterday)
            for day in working_days(max(employee.hire_date, self.start), last):
                key = (employee.pk, day)
                if key in occupied:
                    continue
                if key in suspended:
                    rows.append(Attendance(employee=employee, date=day, status=Attendance.Status.SUSPENDED, note="Mise à pied"))
                    continue
                roll = self.rng.random()
                if roll < p_absent:
                    if self.rng.random() < 0.5:  # une absence sur deux est saisie, l'autre est simplement « non saisie »
                        rows.append(Attendance(employee=employee, date=day, status=Attendance.Status.ABSENT, note=self.rng.choice(["", "Absence justifiée", "Maladie"])))
                    continue
                opening = schedule[day.weekday()].start_time
                opening_minutes = opening.hour * 60 + opening.minute
                late = self.rng.random() < p_late
                arrival = opening_minutes + (self.rng.randint(11, 75) if late else self.rng.randint(-10, 8))
                leave = schedule[day.weekday()].end_time
                departure = leave.hour * 60 + leave.minute + self.rng.randint(0, 45)
                rows.append(Attendance(
                    employee=employee, date=day, check_in=time(arrival // 60, arrival % 60),
                    check_out=time(min(departure, 1439) // 60, min(departure, 1439) % 60),
                    status=Attendance.Status.LATE if late else Attendance.Status.PRESENT,
                    late_minutes=arrival - opening_minutes if late else 0,
                ))
        Attendance.objects.bulk_create(rows, batch_size=1000)
        self.stats["présences saisies"] = Attendance.objects.count()

    # ------------------------------------------------------------------ primes
    def bonuses(self):
        previous = self.today.year - 1
        drafts = hr_services.compute_bonuses(previous)
        for index, bonus in enumerate(drafts):
            hr_services.validate_bonus(bonus.pk)
            if index % 2 == 0:
                hr_services.pay_bonus(bonus.pk)
        self.stats[f"primes {previous}"] = len(drafts)
