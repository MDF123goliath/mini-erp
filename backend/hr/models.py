from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from core.models import BaseModel


class Employee(BaseModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Actif"
        DISMISSED = "dismissed", "Renvoyé"

    # Compte de connexion facultatif : tous les employés n'ont pas accès à l'application.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="employee",
    )
    matricule = models.CharField(max_length=30, unique=True)
    first_name = models.CharField("prénom", max_length=100)
    last_name = models.CharField("nom", max_length=100)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    address = models.TextField("adresse", blank=True)
    hire_date = models.DateField("date d'embauche")
    base_salary = models.DecimalField(
        "salaire de base", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    # « Mis à pied » n'est pas stocké : il se déduit des sanctions en cours.
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    dismissal_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "employee"
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.matricule} {self.full_name}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class Attendance(BaseModel):
    class Status(models.TextChoices):
        PRESENT = "present", "Présent"
        LATE = "late", "En retard"
        ABSENT = "absent", "Absent"
        LEAVE = "leave", "En congé"
        SUSPENDED = "suspended", "Mis à pied"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendances")
    date = models.DateField()
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices)
    late_minutes = models.PositiveIntegerField(default=0)
    note = models.TextField(blank=True)

    class Meta:
        db_table = "attendance"
        ordering = ["-date", "employee__last_name"]
        indexes = [models.Index(fields=["date"])]
        constraints = [
            models.UniqueConstraint(fields=["employee", "date"], name="unique_attendance_day"),
            models.CheckConstraint(
                condition=models.Q(check_in__isnull=True)
                | models.Q(check_out__isnull=True)
                | models.Q(check_out__gt=models.F("check_in")),
                name="attendance_out_after_in",
            ),
        ]


class Sanction(BaseModel):
    class SanctionType(models.TextChoices):
        WARNING = "warning", "Avertissement"
        SUSPENSION = "suspension", "Mise à pied"
        DISMISSAL = "dismissal", "Renvoi"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="sanctions")
    sanction_type = models.CharField(max_length=20, choices=SanctionType.choices)
    reason = models.TextField("motif")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_sanctions"
    )

    class Meta:
        db_table = "sanction"
        ordering = ["-start_date", "-id"]
        indexes = [models.Index(fields=["employee", "start_date"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__isnull=True)
                | models.Q(end_date__gte=models.F("start_date")),
                name="sanction_end_after_start",
            )
        ]


class LeaveType(BaseModel):
    name = models.CharField("nom", max_length=100, unique=True)
    is_paid = models.BooleanField("payé", default=True)
    days_per_year = models.PositiveIntegerField(
        "jours par an", default=0, help_text="0 = pas de plafond annuel."
    )

    class Meta:
        db_table = "leave_type"
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeaveRequest(BaseModel):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        APPROVED = "approved", "Approuvé"
        REJECTED = "rejected", "Refusé"
        CANCELLED = "cancelled", "Annulé"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="requests")
    start_date = models.DateField()
    end_date = models.DateField()
    days_count = models.PositiveIntegerField(help_text="Jours ouvrés de la période.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reason = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="decided_leaves",
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "leave_request"
        ordering = ["-start_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="leave_end_after_start",
            )
        ]


class LeaveBalance(BaseModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE, related_name="balances")
    year = models.PositiveSmallIntegerField()
    entitled_days = models.DecimalField(max_digits=5, decimal_places=1)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        db_table = "leave_balance"
        ordering = ["-year", "employee__last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "leave_type", "year"], name="unique_leave_balance"
            )
        ]

    @property
    def remaining_days(self):
        return self.entitled_days - self.used_days


class AnnualBonus(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        VALIDATED = "validated", "Validée"
        PAID = "paid", "Payée"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="bonuses")
    bonus_rule = models.ForeignKey(
        "settings_app.BonusRule", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="bonuses",
    )
    year = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    computed_details = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "annual_bonus"
        ordering = ["-year", "employee__last_name"]
        constraints = [
            models.UniqueConstraint(fields=["employee", "year"], name="unique_bonus_per_year")
        ]
