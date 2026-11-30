from django.db import migrations

DEFAULT_TYPES = [
    # (nom, payé, jours par an : 0 = pas de plafond)
    ("Congé payé", True, 18),
    ("Congé maladie", True, 0),
    ("Congé sans solde", False, 0),
]


def create_leave_types(apps, schema_editor):
    LeaveType = apps.get_model("hr", "LeaveType")
    for name, is_paid, days in DEFAULT_TYPES:
        LeaveType.objects.get_or_create(
            name=name, defaults={"is_paid": is_paid, "days_per_year": days}
        )


class Migration(migrations.Migration):
    dependencies = [("hr", "0001_initial")]

    operations = [migrations.RunPython(create_leave_types, migrations.RunPython.noop)]
