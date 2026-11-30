from datetime import date, timedelta

import pytest
from django.utils import timezone

from hr import services
from hr.models import LeaveType


@pytest.fixture
def rh_user(create_user):
    return create_user("rachel", role="RH")


@pytest.fixture
def rh_client(api_client, rh_user):
    api_client.force_authenticate(rh_user)
    return api_client


@pytest.fixture
def make_employee(db):
    def _make(first_name="Alice", last_name="Durand", hire_date=date(2025, 1, 1),
              base_salary="100000", **extra):
        return services.create_employee(
            first_name=first_name, last_name=last_name, hire_date=hire_date,
            base_salary=base_salary, **extra,
        )
    return _make


@pytest.fixture
def employee(make_employee):
    return make_employee()


@pytest.fixture
def paid_leave(db):
    return LeaveType.objects.get(name="Congé payé")  # 18 jours par an


@pytest.fixture
def sick_leave(db):
    return LeaveType.objects.get(name="Congé maladie")  # sans plafond


def future_monday():
    """Un lundi situé au moins huit jours dans le futur."""
    today = timezone.localdate()
    return today + timedelta(days=(7 - today.weekday()) % 7 + 7)
