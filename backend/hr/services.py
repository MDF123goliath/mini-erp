"""Règles de gestion du personnel : présences, sanctions, congés et primes annuelles."""
import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from authentication.services import revoke_all_tokens
from core.exceptions import Conflict
from settings_app.models import BonusRule
from settings_app.services import holiday_dates, schedule_by_weekday, working_days

from .models import (
    AnnualBonus,
    Attendance,
    Employee,
    LeaveBalance,
    LeaveRequest,
    Sanction,
)

CENTS = Decimal("0.01")


def _money(value):
    return Decimal(value).quantize(CENTS, rounding=ROUND_HALF_UP)


def _overlap(a_start, a_end, b_start, b_end):
    return a_start <= b_end and b_start <= a_end


# ---------------------------------------------------------------------------
# Employés
# ---------------------------------------------------------------------------
@transaction.atomic
def create_employee(*, matricule="", **fields):
    employee = Employee.objects.create(
        matricule=matricule or f"TMP-{uuid.uuid4().hex}", **fields
    )
    if not matricule:
        employee.matricule = f"EMP-{employee.pk:05d}"
        employee.save(update_fields=["matricule", "updated_at"])
    return employee


def is_suspended_on(employee, day):
    return Sanction.objects.filter(
        employee=employee,
        sanction_type=Sanction.SanctionType.SUSPENSION,
        start_date__lte=day,
        end_date__gte=day,
    ).exists()


# ---------------------------------------------------------------------------
# Présences
# ---------------------------------------------------------------------------
def compute_late_minutes(day, check_in):
    """Minutes de retard au-delà de la tolérance (0 si à l'heure ou jour non ouvré)."""
    if check_in is None:
        return 0
    entry = schedule_by_weekday().get(day.weekday())
    if not entry or not entry.is_working_day or entry.start_time is None:
        return 0
    if day in holiday_dates(day, day):
        return 0
    late = (check_in.hour * 60 + check_in.minute) - (
        entry.start_time.hour * 60 + entry.start_time.minute
    )
    return late if late > entry.late_tolerance_min else 0


def resolve_attendance(employee, day, check_in, check_out, status):
    """Valide une présence et retourne (statut, minutes de retard)."""
    Status = Attendance.Status
    if day < employee.hire_date:
        raise ValidationError({"date": "Cette date précède l'embauche de l'employé."})
    if employee.status == Employee.Status.DISMISSED and day > employee.dismissal_date:
        raise ValidationError({"date": "L'employé a été renvoyé avant cette date."})
    if check_in and check_out and check_out <= check_in:
        raise ValidationError({"check_out": "L'heure de départ doit suivre l'heure d'arrivée."})

    if is_suspended_on(employee, day):
        if check_in or status not in (None, Status.SUSPENDED):
            raise ValidationError({"status": "L'employé est en mise à pied ce jour-là."})
        return Status.SUSPENDED, 0
    if status == Status.SUSPENDED:
        raise ValidationError({"status": "Aucune mise à pied n'est en cours ce jour-là."})

    if status == Status.LEAVE and not LeaveRequest.objects.filter(
        employee=employee, status=LeaveRequest.Status.APPROVED,
        start_date__lte=day, end_date__gte=day,
    ).exists():
        raise ValidationError({"status": "Aucun congé approuvé ce jour-là."})
    if status in (Status.ABSENT, Status.LEAVE):
        if check_in:
            raise ValidationError({"check_in": "Pas d'heure d'arrivée pour ce statut."})
        return status, 0

    if status is None:
        if check_in is None:
            raise ValidationError({"status": "Indiquez le statut ou l'heure d'arrivée."})
        late = compute_late_minutes(day, check_in)
        return (Status.LATE if late else Status.PRESENT), late
    if status == Status.PRESENT:
        return Status.PRESENT, 0  # retard excusé
    return Status.LATE, compute_late_minutes(day, check_in)


# ---------------------------------------------------------------------------
# Statistiques de présence (synthèse et primes)
# ---------------------------------------------------------------------------
def period_stats(employees, start, end, today=None):
    """Présences par employé sur [start, end], limitées à aujourd'hui.

    Les jours ouvrés sans présence enregistrée comptent comme des absences ;
    les congés approuvés sont retirés des jours attendus.
    """
    today = today or timezone.localdate()
    effective_end = min(end, today)
    days = working_days(start, effective_end) if effective_end >= start else []

    counts = {}
    if days or effective_end >= start:
        rows = (
            Attendance.objects.filter(
                employee__in=[e.pk for e in employees], date__range=(start, effective_end)
            )
            .values("employee_id", "status")
            .annotate(n=Count("id"))
        )
        for row in rows:
            counts.setdefault(row["employee_id"], {})[row["status"]] = row["n"]

    stats = {}
    for employee in employees:
        lower = max(start, employee.hire_date)
        upper = effective_end
        if employee.dismissal_date:
            upper = min(upper, employee.dismissal_date)
        expected = sum(1 for d in days if lower <= d <= upper)
        c = counts.get(employee.pk, {})
        attended = c.get("present", 0) + c.get("late", 0)
        leave = c.get("leave", 0)
        suspended = c.get("suspended", 0)
        denominator = max(expected - leave, 0)
        rate = None
        if denominator:
            rate = min(Decimal(100), Decimal(attended) * 100 / Decimal(denominator))
        stats[employee.pk] = {
            "expected_days": expected,
            "present_days": attended,
            "late_days": c.get("late", 0),
            "leave_days": leave,
            "suspended_days": suspended,
            "absent_days": max(denominator - attended - suspended, 0),
            "attendance_rate": None if rate is None else float(rate.quantize(Decimal("0.1"))),
        }
    return stats


def attendance_summary(start, end, today=None):
    """Synthèse par employé sur [start, end], du plus au moins assidu.

    Les employés sans jour attendu (taux inconnu) sont placés en fin de liste.
    """
    employees = list(
        Employee.objects.filter(hire_date__lte=end).exclude(
            status=Employee.Status.DISMISSED, dismissal_date__lt=start
        )
    )
    stats = period_stats(employees, start, end, today)
    rows = [
        {"employee": e.pk, "employee_name": e.full_name, "matricule": e.matricule, **stats[e.pk]}
        for e in employees
    ]
    rows.sort(
        key=lambda r: (
            r["attendance_rate"] is None,
            -(r["attendance_rate"] or 0),
            r["employee_name"],
        )
    )
    return rows


# ---------------------------------------------------------------------------
# Congés
# ---------------------------------------------------------------------------
def _get_balance(employee, leave_type, year, lock=False):
    queryset = LeaveBalance.objects
    if lock:
        queryset = queryset.select_for_update()
    balance, _ = queryset.get_or_create(
        employee=employee, leave_type=leave_type, year=year,
        defaults={"entitled_days": leave_type.days_per_year},
    )
    return balance


@transaction.atomic
def create_leave_request(*, employee, leave_type, start_date, end_date, reason=""):
    employee = Employee.objects.select_for_update().get(pk=employee.pk)
    if employee.status == Employee.Status.DISMISSED:
        raise ValidationError({"employee": "Cet employé a été renvoyé."})
    if end_date < start_date:
        raise ValidationError({"end_date": "La fin doit suivre le début."})
    if start_date < employee.hire_date:
        raise ValidationError({"start_date": "Cette date précède l'embauche de l'employé."})
    if start_date.year != end_date.year:
        raise ValidationError(
            "Une demande ne peut pas chevaucher deux années : faites deux demandes."
        )
    days = working_days(start_date, end_date)
    if not days:
        raise ValidationError("La période ne contient aucun jour ouvré.")

    overlapping = LeaveRequest.objects.filter(
        employee=employee,
        status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
        start_date__lte=end_date,
        end_date__gte=start_date,
    ).exists()
    if overlapping:
        raise ValidationError("Cette période chevauche une autre demande de congé.")
    if Sanction.objects.filter(
        employee=employee, sanction_type=Sanction.SanctionType.SUSPENSION,
        start_date__lte=end_date, end_date__gte=start_date,
    ).exists():
        raise ValidationError("Cette période chevauche une mise à pied.")

    if leave_type.days_per_year > 0:
        balance = _get_balance(employee, leave_type, start_date.year, lock=True)
        pending = sum(
            r.days_count
            for r in LeaveRequest.objects.filter(
                employee=employee, leave_type=leave_type,
                status=LeaveRequest.Status.PENDING, start_date__year=start_date.year,
            )
        )
        available = balance.entitled_days - balance.used_days - pending
        if len(days) > available:
            raise ValidationError(
                {"leave_type": f"Solde insuffisant : {available} jour(s) disponible(s)."}
            )

    return LeaveRequest.objects.create(
        employee=employee, leave_type=leave_type, start_date=start_date,
        end_date=end_date, days_count=len(days), reason=reason,
    )


def _release_leave(leave):
    """Restitue le solde et retire les présences « congé » d'un congé approuvé."""
    if leave.leave_type.days_per_year > 0:
        balance = _get_balance(leave.employee, leave.leave_type, leave.start_date.year, lock=True)
        balance.used_days = max(balance.used_days - leave.days_count, 0)
        balance.save(update_fields=["used_days", "updated_at"])
    Attendance.objects.filter(
        employee=leave.employee, status=Attendance.Status.LEAVE,
        date__range=(leave.start_date, leave.end_date),
    ).delete()


@transaction.atomic
def approve_leave(leave_id, user):
    leave = (
        LeaveRequest.objects.select_for_update()
        .select_related("employee__user", "leave_type").get(pk=leave_id)
    )
    if leave.status != LeaveRequest.Status.PENDING:
        raise Conflict("Seule une demande en attente peut être approuvée.")
    if leave.employee.user_id and leave.employee.user_id == user.pk:
        raise PermissionDenied("Vous ne pouvez pas approuver votre propre demande.")
    if leave.employee.status == Employee.Status.DISMISSED:
        raise Conflict("Cet employé a été renvoyé.")
    if Sanction.objects.filter(
        employee=leave.employee, sanction_type=Sanction.SanctionType.SUSPENSION,
        start_date__lte=leave.end_date, end_date__gte=leave.start_date,
    ).exists():
        raise Conflict("Une mise à pied chevauche cette période.")

    days = working_days(leave.start_date, leave.end_date)
    for day in days:
        existing = Attendance.objects.filter(employee=leave.employee, date=day).first()
        if existing and existing.status != Attendance.Status.LEAVE:
            raise Conflict(f"Une présence est déjà enregistrée le {day:%d/%m/%Y}.")

    if leave.leave_type.days_per_year > 0:
        balance = _get_balance(leave.employee, leave.leave_type, leave.start_date.year, lock=True)
        if balance.entitled_days - balance.used_days < leave.days_count:
            raise Conflict("Solde de congés insuffisant.")
        balance.used_days += leave.days_count
        balance.save(update_fields=["used_days", "updated_at"])

    for day in days:
        Attendance.objects.get_or_create(
            employee=leave.employee, date=day,
            defaults={"status": Attendance.Status.LEAVE, "note": leave.leave_type.name},
        )
    leave.status = LeaveRequest.Status.APPROVED
    leave.decided_by = user
    leave.decided_at = timezone.now()
    leave.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    return leave


@transaction.atomic
def reject_leave(leave_id, user):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave_id)
    if leave.status != LeaveRequest.Status.PENDING:
        raise Conflict("Seule une demande en attente peut être refusée.")
    leave.status = LeaveRequest.Status.REJECTED
    leave.decided_by = user
    leave.decided_at = timezone.now()
    leave.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    return leave


@transaction.atomic
def cancel_leave(leave_id, *, force=False):
    leave = (
        LeaveRequest.objects.select_for_update()
        .select_related("employee", "leave_type").get(pk=leave_id)
    )
    if leave.status == LeaveRequest.Status.APPROVED:
        if not force and leave.start_date <= timezone.localdate():
            raise Conflict("Ce congé a déjà commencé : il ne peut plus être annulé.")
        _release_leave(leave)
    elif leave.status != LeaveRequest.Status.PENDING:
        raise Conflict("Cette demande ne peut plus être annulée.")
    leave.status = LeaveRequest.Status.CANCELLED
    leave.save(update_fields=["status", "updated_at"])
    return leave


# ---------------------------------------------------------------------------
# Sanctions
# ---------------------------------------------------------------------------
@transaction.atomic
def issue_sanction(*, employee, issued_by, sanction_type, reason, start_date, end_date=None):
    Type = Sanction.SanctionType
    employee = Employee.objects.select_for_update().select_related("user").get(pk=employee.pk)
    if employee.status == Employee.Status.DISMISSED:
        raise ValidationError({"employee": "Cet employé a déjà été renvoyé."})
    if start_date < employee.hire_date:
        raise ValidationError({"start_date": "Cette date précède l'embauche de l'employé."})

    if sanction_type == Type.SUSPENSION:
        if end_date is None or end_date < start_date:
            raise ValidationError(
                {"end_date": "Une mise à pied a une date de fin, après le début."}
            )
        if Sanction.objects.filter(
            employee=employee, sanction_type=Type.SUSPENSION,
            start_date__lte=end_date, end_date__gte=start_date,
        ).exists():
            raise ValidationError({"start_date": "Une mise à pied existe déjà sur cette période."})
        if LeaveRequest.objects.filter(
            employee=employee, status=LeaveRequest.Status.APPROVED,
            start_date__lte=end_date, end_date__gte=start_date,
        ).exists():
            raise Conflict("Un congé approuvé chevauche cette période : annulez-le d'abord.")
    else:
        end_date = None

    sanction = Sanction.objects.create(
        employee=employee, sanction_type=sanction_type, reason=reason,
        start_date=start_date, end_date=end_date, issued_by=issued_by,
    )

    if sanction_type == Type.DISMISSAL:
        employee.status = Employee.Status.DISMISSED
        employee.dismissal_date = start_date
        employee.save(update_fields=["status", "dismissal_date", "updated_at"])
        for leave in employee.leave_requests.filter(status=LeaveRequest.Status.PENDING):
            cancel_leave(leave.pk)
        for leave in employee.leave_requests.filter(
            status=LeaveRequest.Status.APPROVED, start_date__gt=start_date
        ):
            cancel_leave(leave.pk, force=True)
        if employee.user:
            employee.user.is_active = False
            employee.user.save(update_fields=["is_active"])
            revoke_all_tokens(employee.user)
    return sanction


# ---------------------------------------------------------------------------
# Primes annuelles
# ---------------------------------------------------------------------------
def _seniority_months(hire_date, reference):
    months = (reference.year - hire_date.year) * 12 + (reference.month - hire_date.month)
    if reference.day < hire_date.day:
        months -= 1
    return max(months, 0)


def _evaluate_bonus(employee, year, rules, stats):
    """Retourne (règle, montant, détails) de la meilleure règle applicable, ou None."""
    year_end = date(year, 12, 31)
    months = _seniority_months(employee.hire_date, year_end)
    rate = stats["attendance_rate"]
    best = None
    for rule in rules:
        if rule.role_id and not (employee.user and employee.user.role_id == rule.role_id):
            continue
        if months < rule.min_seniority_months:
            continue
        if rule.min_attendance_pct is not None and (
            rate is None or Decimal(str(rate)) < rule.min_attendance_pct
        ):
            continue
        if rule.rule_type == BonusRule.RuleType.FIXED:
            amount = rule.value
        elif rule.rule_type == BonusRule.RuleType.PERCENT_SALARY:
            amount = employee.base_salary * rule.value / 100
        else:  # proportionnelle à l'assiduité
            amount = rule.value * Decimal(str(rate or 0)) / 100
        amount = _money(amount)
        if amount > 0 and (best is None or amount > best[1]):
            best = (rule, amount)
    if best is None:
        return None
    rule, amount = best
    return rule, amount, {
        "rule": rule.name,
        "rule_type": rule.rule_type,
        "seniority_months": months,
        **stats,
    }


@transaction.atomic
def compute_bonuses(year, today=None):
    """Calcule (ou recalcule) les primes brouillon de l'année pour les employés actifs.

    Les primes déjà validées ou payées ne sont jamais modifiées.
    Retourne la liste des primes brouillon créées ou mises à jour.
    """
    today = today or timezone.localdate()
    rules = list(BonusRule.objects.filter(is_active=True).select_related("role"))
    employees = list(
        Employee.objects.filter(status=Employee.Status.ACTIVE, hire_date__lte=date(year, 12, 31))
        .select_related("user")
    )
    stats = period_stats(employees, date(year, 1, 1), date(year, 12, 31), today)

    drafts = []
    for employee in employees:
        existing = AnnualBonus.objects.filter(employee=employee, year=year).first()
        if existing and existing.status != AnnualBonus.Status.DRAFT:
            continue
        result = _evaluate_bonus(employee, year, rules, stats[employee.pk])
        if result is None:
            if existing:
                existing.delete()
            continue
        rule, amount, details = result
        bonus, _ = AnnualBonus.objects.update_or_create(
            employee=employee, year=year,
            defaults={
                "bonus_rule": rule, "amount": amount, "computed_details": details,
                "status": AnnualBonus.Status.DRAFT,
            },
        )
        drafts.append(bonus)
    return drafts


@transaction.atomic
def validate_bonus(bonus_id):
    bonus = AnnualBonus.objects.select_for_update().get(pk=bonus_id)
    if bonus.status != AnnualBonus.Status.DRAFT:
        raise Conflict("Seule une prime en brouillon peut être validée.")
    bonus.status = AnnualBonus.Status.VALIDATED
    bonus.save(update_fields=["status", "updated_at"])
    return bonus


@transaction.atomic
def pay_bonus(bonus_id):
    bonus = AnnualBonus.objects.select_for_update().get(pk=bonus_id)
    if bonus.status != AnnualBonus.Status.VALIDATED:
        raise Conflict("Seule une prime validée peut être payée.")
    bonus.status = AnnualBonus.Status.PAID
    bonus.paid_at = timezone.now()
    bonus.save(update_fields=["status", "paid_at", "updated_at"])
    return bonus


def compute_payslip(employee, year, month, today=None):
    """Calcule les éléments de paie d'un employé pour un mois donné."""
    today = today or timezone.localdate()
    try:
        start = date(year, month, 1)
    except ValueError:
        raise ValidationError({"month": "Indiquez une année et un mois valides (1 à 12)."})
    if start > today:
        raise ValidationError({"month": "Impossible de générer une fiche de paie pour un mois futur."})

    end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    if start > end or employee.hire_date > end:
        raise ValidationError({"month": "L'employé n'était pas encore embauché sur cette période."})
    if employee.dismissal_date and employee.dismissal_date < start:
        raise ValidationError({"month": "L'employé avait déjà quitté l'entreprise avant cette période."})

    month_days = working_days(start, end)
    total_month_days = len(month_days)
    emp_start = max(start, employee.hire_date)
    emp_end = min(end, employee.dismissal_date or end)
    employed_days = sum(1 for d in month_days if emp_start <= d <= emp_end)

    stats = period_stats([employee], start, end, today=today)[employee.pk]
    effective_end = min(emp_end, today)

    # Jours de mise à pied issus des sanctions mais non encore saisis dans Attendance
    recorded_dates = set(
        Attendance.objects.filter(
            employee=employee, date__range=(emp_start, effective_end)
        ).values_list("date", flat=True)
    )
    sanction_dates = set()
    suspensions = Sanction.objects.filter(
        employee=employee,
        sanction_type=Sanction.SanctionType.SUSPENSION,
        start_date__lte=effective_end,
        end_date__gte=emp_start,
    )
    for sanction in suspensions:
        sanction_dates.update(
            working_days(max(sanction.start_date, emp_start), min(sanction.end_date, effective_end))
        )
    unrecorded_sanction_days = len(sanction_dates - recorded_dates)
    suspended_days = stats["suspended_days"] + unrecorded_sanction_days
    absent_days = max(stats["absent_days"] - unrecorded_sanction_days, 0)

    unpaid_leave_days = 0
    unpaid_leaves = LeaveRequest.objects.filter(
        employee=employee,
        status=LeaveRequest.Status.APPROVED,
        leave_type__is_paid=False,
        start_date__lte=effective_end,
        end_date__gte=emp_start,
    )
    for leave in unpaid_leaves:
        unpaid_leave_days += len(
            working_days(max(leave.start_date, emp_start), min(leave.end_date, effective_end))
        )

    base_salary = _money(employee.base_salary)
    if total_month_days == 0:
        prorated_salary = Decimal("0.00")
        daily_rate = Decimal("0")
    else:
        daily_rate = base_salary / Decimal(total_month_days)
        prorated_salary = (
            base_salary
            if employed_days == total_month_days
            else _money(daily_rate * Decimal(employed_days))
        )

    unpaid_days = absent_days + suspended_days + unpaid_leave_days
    absence_deduction = min(_money(daily_rate * Decimal(unpaid_days)), prorated_salary)

    bonus_amount = _money(
        AnnualBonus.objects.filter(
            employee=employee,
            status=AnnualBonus.Status.PAID,
            paid_at__year=year,
            paid_at__month=month,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )

    net_salary = prorated_salary - absence_deduction + bonus_amount
    return {
        "year": year,
        "month": month,
        "start": start,
        "end": end,
        "total_month_days": total_month_days,
        "employed_days": employed_days,
        "base_salary": base_salary,
        "prorated_salary": prorated_salary,
        "present_days": stats["present_days"],
        "late_days": stats["late_days"],
        "paid_leave_days": max(stats["leave_days"] - unpaid_leave_days, 0),
        "unpaid_leave_days": unpaid_leave_days,
        "absent_days": absent_days,
        "suspended_days": suspended_days,
        "unpaid_days": unpaid_days,
        "absence_deduction": absence_deduction,
        "bonus_amount": bonus_amount,
        "net_salary": net_salary,
    }