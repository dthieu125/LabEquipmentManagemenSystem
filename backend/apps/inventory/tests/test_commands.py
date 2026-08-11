import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.inventory.models import Equipment


@pytest.mark.django_db
def test_seed_demo_data_assigns_demo_owners() -> None:
    call_command("seed_demo_data")

    owners = User.objects.filter(
        email__in=("alex@example.com", "maria@example.com", "tuan@example.com")
    )
    assert owners.count() == 3
    assert all(owner.is_active for owner in owners)

    equipment = Equipment.objects.exclude(owner__isnull=True)
    assert equipment.exists()
    assert equipment.count() == Equipment.objects.count()
    assert equipment.filter(owner__in=owners).count() == Equipment.objects.count()


@pytest.mark.django_db
def test_seed_demo_data_is_idempotent() -> None:
    call_command("seed_demo_data")
    first = Equipment.objects.count()

    call_command("seed_demo_data")

    assert Equipment.objects.count() == first
    assert Equipment.objects.exclude(owner__isnull=True).count() == first
