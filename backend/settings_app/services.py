"""Calendrier de l'entreprise : jours ouvrés et jours fériés."""
from datetime import timedelta

from .models import CompanyHoliday, WorkSchedule


def schedule_by_weekday():
    """{0: WorkSchedule(lundi), ..., 6: WorkSchedule(dimanche)}"""
    return {schedule.weekday: schedule for schedule in WorkSchedule.objects.all()}


def holiday_dates(start, end):
    return set(
        CompanyHoliday.objects.filter(date__range=(start, end)).values_list("date", flat=True)
    )


def working_days(start, end):
    """Jours ouvrés (selon l'emploi du temps, hors jours fériés) entre deux dates incluses."""
    if end < start:
        return []
    schedule = schedule_by_weekday()
    holidays = holiday_dates(start, end)
    days = []
    day = start
    while day <= end:
        entry = schedule.get(day.weekday())
        if entry and entry.is_working_day and day not in holidays:
            days.append(day)
        day += timedelta(days=1)
    return days
