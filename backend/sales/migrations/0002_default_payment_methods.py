from django.db import migrations

DEFAULT_METHODS = ["Espèces", "Mobile money", "Carte bancaire", "Virement"]


def create_methods(apps, schema_editor):
    PaymentMethod = apps.get_model("sales", "PaymentMethod")
    for name in DEFAULT_METHODS:
        PaymentMethod.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("sales", "0001_initial")]

    operations = [migrations.RunPython(create_methods, migrations.RunPython.noop)]
