import pytest
from django.core.management import call_command

from authentication.models import Role, User


@pytest.mark.django_db
def test_seed_demo_is_idempotent():
    call_command("seed_demo", force=True)
    call_command("seed_demo", force=True)

    assert Role.objects.count() == 4
    assert User.objects.count() == 4
    assert User.objects.get(username="admin").role.name == "Admin"
