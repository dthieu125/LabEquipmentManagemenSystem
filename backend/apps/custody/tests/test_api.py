from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.common.models import AuditLog
from apps.custody.models import (
    BorrowStatus,
    BorrowTransaction,
    BorrowTransactionItem,
    DestinationType,
    EquipmentMovement,
    MovementType,
)
from apps.inventory.models import Equipment, EquipmentStatus, Location


def authenticate(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)


def checkout_payload(
    *,
    borrower: User,
    equipment: list[Equipment],
    location: Location | None,
    destination_type: str = DestinationType.INSIDE_LAB,
    external_destination: str = "",
) -> dict[str, object]:
    return {
        "borrower": str(borrower.id),
        "items": [
            {"equipment": str(item.id), "checkout_condition": "Operational"} for item in equipment
        ],
        "purpose": "Bench verification",
        "due_at": (timezone.now() + timedelta(days=7)).isoformat(),
        "destination_type": destination_type,
        "destination_location": str(location.id) if location else None,
        "external_destination": external_destination,
        "notes": "Handle with care",
    }


@pytest.mark.django_db
def test_custody_endpoints_require_authentication(api_client: APIClient) -> None:
    response = api_client.get(reverse("custody:transaction-list"))

    assert response.status_code == 401


@pytest.mark.django_db
def test_checkout_updates_custody_and_records_movement(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
    location: Location,
) -> None:
    authenticate(api_client, user)

    response = api_client.post(
        reverse("custody:transaction-list"),
        checkout_payload(borrower=borrower, equipment=[equipment], location=location),
        format="json",
    )

    assert response.status_code == 201, response.json()
    assert response.json()["status"] == BorrowStatus.OPEN
    assert response.json()["open_item_count"] == 1
    equipment.refresh_from_db()
    assert equipment.status == EquipmentStatus.CHECKED_OUT
    assert equipment.current_custodian == borrower
    assert EquipmentMovement.objects.filter(
        equipment=equipment,
        movement_type=MovementType.CHECKOUT,
    ).exists()
    assert AuditLog.objects.filter(action="equipment.checked_out").exists()


@pytest.mark.django_db
def test_outside_checkout_tracks_external_destination(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
) -> None:
    authenticate(api_client, user)

    response = api_client.post(
        reverse("custody:transaction-list"),
        checkout_payload(
            borrower=borrower,
            equipment=[equipment],
            location=None,
            destination_type=DestinationType.OUTSIDE_LAB,
            external_destination="Customer Site A",
        ),
        format="json",
    )

    assert response.status_code == 201, response.json()
    equipment.refresh_from_db()
    assert equipment.current_location is None
    assert equipment.current_external_location == "Customer Site A"
    assert response.json()["external_destination"] == "Customer Site A"


@pytest.mark.django_db
def test_unavailable_equipment_cannot_be_checked_out_twice(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
    location: Location,
) -> None:
    authenticate(api_client, user)
    payload = checkout_payload(borrower=borrower, equipment=[equipment], location=location)
    first_response = api_client.post(reverse("custody:transaction-list"), payload, format="json")
    second_response = api_client.post(reverse("custody:transaction-list"), payload, format="json")

    assert first_response.status_code == 201
    assert second_response.status_code == 400
    assert "Unavailable equipment" in second_response.json()["items"]
    assert BorrowTransaction.objects.count() == 1


@pytest.mark.django_db
def test_partial_and_final_return_update_each_equipment(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
    second_equipment: Equipment,
    location: Location,
) -> None:
    authenticate(api_client, user)
    checkout_response = api_client.post(
        reverse("custody:transaction-list"),
        checkout_payload(
            borrower=borrower,
            equipment=[equipment, second_equipment],
            location=location,
        ),
        format="json",
    )
    transaction_id = checkout_response.json()["id"]
    first_item, second_item = checkout_response.json()["items"]
    return_url = reverse("custody:transaction-return-items", args=(transaction_id,))

    partial_response = api_client.post(
        return_url,
        {
            "return_location": str(location.id),
            "items": [
                {
                    "item_id": first_item["id"],
                    "return_condition": "good",
                    "return_notes": "Returned complete",
                }
            ],
        },
        format="json",
    )

    assert partial_response.status_code == 200, partial_response.json()
    assert partial_response.json()["status"] == BorrowStatus.PARTIALLY_RETURNED
    assert partial_response.json()["open_item_count"] == 1
    equipment.refresh_from_db()
    second_equipment.refresh_from_db()
    assert equipment.status == EquipmentStatus.AVAILABLE
    assert equipment.current_custodian is None
    assert second_equipment.status == EquipmentStatus.CHECKED_OUT

    final_response = api_client.post(
        return_url,
        {
            "return_location": str(location.id),
            "items": [
                {
                    "item_id": second_item["id"],
                    "return_condition": "needs_inspection",
                    "return_notes": "Inspect probe input",
                }
            ],
        },
        format="json",
    )

    assert final_response.status_code == 200
    assert final_response.json()["status"] == BorrowStatus.RETURNED
    second_equipment.refresh_from_db()
    assert second_equipment.status == EquipmentStatus.UNDER_MAINTENANCE
    assert EquipmentMovement.objects.filter(movement_type=MovementType.RETURN).count() == 2


@pytest.mark.django_db
def test_statistics_and_movement_filter(
    api_client: APIClient,
    user: User,
    borrower: User,
    equipment: Equipment,
    location: Location,
) -> None:
    authenticate(api_client, user)
    old_checkout = timezone.now() - timedelta(days=3)
    transaction_record = BorrowTransaction.objects.create(
        transaction_number="BR-OVERDUE-1",
        borrower=borrower,
        issued_by=user,
        purpose="Overdue test",
        destination_type=DestinationType.INSIDE_LAB,
        destination_location=location,
        checked_out_at=old_checkout,
        due_at=old_checkout + timedelta(days=1),
    )
    BorrowTransactionItem.objects.create(
        transaction=transaction_record,
        equipment=equipment,
    )
    EquipmentMovement.objects.create(
        equipment=equipment,
        movement_type=MovementType.CHECKOUT,
        transaction=transaction_record,
        to_location=location,
        to_custodian=borrower,
        moved_by=user,
    )

    statistics_response = api_client.get(reverse("custody:transaction-statistics"))
    movement_response = api_client.get(
        reverse("custody:movement-list"),
        {"equipment": str(equipment.id)},
    )

    assert statistics_response.json() == {
        "active_transactions": 1,
        "checked_out_equipment": 1,
        "overdue_transactions": 1,
        "active_borrowers": 1,
    }
    assert movement_response.status_code == 200
    assert movement_response.json()["count"] == 1


@pytest.mark.django_db
def test_database_prevents_two_open_items_for_one_equipment(
    user: User,
    borrower: User,
    equipment: Equipment,
    location: Location,
) -> None:
    first = BorrowTransaction.objects.create(
        transaction_number="BR-UNIQUE-1",
        borrower=borrower,
        issued_by=user,
        purpose="First",
        destination_type=DestinationType.INSIDE_LAB,
        destination_location=location,
        due_at=timezone.now() + timedelta(days=1),
    )
    second = BorrowTransaction.objects.create(
        transaction_number="BR-UNIQUE-2",
        borrower=borrower,
        issued_by=user,
        purpose="Second",
        destination_type=DestinationType.INSIDE_LAB,
        destination_location=location,
        due_at=timezone.now() + timedelta(days=1),
    )
    BorrowTransactionItem.objects.create(transaction=first, equipment=equipment)

    with pytest.raises(IntegrityError), transaction.atomic():
        BorrowTransactionItem.objects.create(transaction=second, equipment=equipment)
