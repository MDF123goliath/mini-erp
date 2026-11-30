from django.contrib import admin

from .models import BonusRule, CompanyHoliday, CompanyProfile, WorkSchedule

admin.site.register([WorkSchedule, CompanyHoliday, BonusRule, CompanyProfile])
