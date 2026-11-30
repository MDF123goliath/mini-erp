from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import BaseModel


class WorkSchedule(BaseModel):
    """Emploi du temps de l'entreprise : une ligne par jour de la semaine."""

    WEEKDAYS = [
        (0, "Lundi"),
        (1, "Mardi"),
        (2, "Mercredi"),
        (3, "Jeudi"),
        (4, "Vendredi"),
        (5, "Samedi"),
        (6, "Dimanche"),
    ]

    weekday = models.SmallIntegerField(choices=WEEKDAYS, unique=True)
    is_working_day = models.BooleanField("jour ouvré", default=True)
    start_time = models.TimeField("heure de début", null=True, blank=True)
    end_time = models.TimeField("heure de fin", null=True, blank=True)
    late_tolerance_min = models.PositiveIntegerField("tolérance de retard (min)", default=10)

    class Meta:
        db_table = "work_schedule"
        ordering = ["weekday"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(is_working_day=False)
                | models.Q(
                    start_time__isnull=False,
                    end_time__isnull=False,
                    end_time__gt=models.F("start_time"),
                ),
                name="work_schedule_valid_hours",
            )
        ]

    def __str__(self):
        return self.get_weekday_display()


class CompanyHoliday(BaseModel):
    date = models.DateField(unique=True)
    label = models.CharField("libellé", max_length=150)

    class Meta:
        db_table = "company_holiday"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.label}"


class BonusRule(BaseModel):
    """Règle de calcul de la prime annuelle (utilisée par le module Personnel)."""

    class RuleType(models.TextChoices):
        FIXED = "fixed", "Montant fixe"
        PERCENT_SALARY = "percent_salary", "Pourcentage du salaire"
        ATTENDANCE_BASED = "attendance_based", "Proportionnelle à l'assiduité"

    name = models.CharField("nom", max_length=150)
    rule_type = models.CharField(max_length=20, choices=RuleType.choices)
    value = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)],
        help_text="Montant (fixe ou maximum) ou pourcentage du salaire selon le type.",
    )
    min_attendance_pct = models.DecimalField(
        "assiduité minimale (%)", max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    min_seniority_months = models.PositiveIntegerField("ancienneté minimale (mois)", default=0)
    role = models.ForeignKey(
        "authentication.Role", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="bonus_rules",
        help_text="Vide : s'applique à tous les rôles.",
    )
    is_active = models.BooleanField("active", default=True)

    class Meta:
        db_table = "bonus_rule"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CompanyProfile(BaseModel):
    """Informations de l'entreprise (une seule ligne) : en-tête des factures, taux de taxe."""

    name = models.CharField("nom", max_length=150, default="Mini-ERP")
    address = models.TextField("adresse", blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    tax_rate = models.DecimalField(
        "taux de taxe (%)", max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )

    class Meta:
        db_table = "company_profile"

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        """Retourne l'unique profil, créé à la demande (reprend les anciens réglages éventuels)."""
        from django.conf import settings

        profile, _ = cls.objects.get_or_create(
            pk=1,
            defaults={
                "name": getattr(settings, "COMPANY_NAME", "Mini-ERP"),
                "tax_rate": getattr(settings, "SALES_TAX_RATE", 0),
            },
        )
        return profile
