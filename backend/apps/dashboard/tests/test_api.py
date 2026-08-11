from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.common.services import record_audit
from apps.custody.models import BorrowTransaction, DestinationType
from apps.inventory.models import Equipment, EquipmentStatus, Location


@pytest.mark.django_db
def test_dashboard_requires_authentication(api_client: APIClient) -> None:
    assert api_client.get(reverse("dashboard:summary")).status_code == 401


@pytest.mark.django_db
def test_dashboard_summarizes_inventory_custody_locations_and_activity(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
    second_equipment: Equipment,
    location: Location,
) -> None:
    equipment.status = EquipmentStatus.CHECKED_OUT
    equipment.owner = borrower
    equipment.current_location = None
    equipment.current_external_location = "Customer Site A"
    equipment.save()
    old_checkout = timezone.now() - timedelta(days=3)
    BorrowTransaction.objects.create(
        transaction_number="BR-DASHBOARD-1",
        borrower=borrower,
        issued_by=user,
        purpose="Dashboard test",
        destination_type=DestinationType.OUTSIDE_LAB,
        external_destination="Customer Site A",
        checked_out_at=old_checkout,
        due_at=old_checkout + timedelta(days=1),
    )
    record_audit(
        actor=user,
        action="equipment.checked_out",
        entity_type="equipment",
        entity_id=equipment.id,
    )
    api_client.force_authenticate(user=user)

    response = api_client.get(reverse("dashboard:summary"))

    assert response.status_code == 200
    assert response.json()["metrics"] == {
        "total_equipment": 2,
        "available_equipment": 1,
        "checked_out_equipment": 1,
        "outside_lab_equipment": 1,
        "inside_lab_equipment": 1,
        "unassigned_equipment": 0,
        "category_count": 1,
        "owner_count": 1,
        "active_borrowers": 1,
        "overdue_transactions": 1,
    }
    assert response.json()["owners"][0]["email"] == borrower.email
    assert response.json()["owners"][0]["equipment"][0]["equipment_id"] == equipment.equipment_id
    assert response.json()["by_owner"][0] == {
        "owner_id": str(borrower.id),
        "label": borrower.display_name or borrower.get_full_name() or borrower.email,
        "count": 1,
    }
    assert response.json()["by_location"][0]["label"] == location.name
    assert response.json()["recent_activity"][0]["action"] == "equipment.checked_out"
