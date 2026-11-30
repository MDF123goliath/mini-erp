from datetime import time

from django.db import migrations


def create_default_schedule(apps, schema_editor):
    WorkSchedule = apps.get_model("settings_app", "WorkSchedule")
    for weekday in range(7):
        working = weekday < 5  # lundi à vendredi
        WorkSchedule.objects.get_or_create(
            weekday=weekday,
            defaults={
                "is_working_day": working,
                "start_time": time(8, 0) if working else None,
                "end_time": time(17, 0) if working else None,
                "late_tolerance_min": 10,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("settings_app", "0001_initial")]

    operations = [migrations.RunPython(create_default_schedule, migrations.RunPython.noop)]
