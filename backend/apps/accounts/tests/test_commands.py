import pytest
from django.core.management import call_command

from apps.accounts.models import User


@pytest.mark.django_db
def test_seed_demo_admin_creates_and_resets_requested_account() -> None:
    call_command(
        "seed_demo_admin",
        email="admin@lab.local",
        password="Pass1234",
    )
    user = User.objects.get(email="admin@lab.local")

    assert user.is_active
    assert user.is_staff
    assert user.is_superuser
    assert user.check_password("Pass1234")
    assert user.role_memberships.filter(role__name="System Administrator").exists()
