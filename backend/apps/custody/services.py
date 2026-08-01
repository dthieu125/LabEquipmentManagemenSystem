import uuid
from typing import Any

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.common.services import record_audit
from apps.custody.models import (
    BorrowStatus,
    BorrowTransaction,
    BorrowTransactionItem,
    DestinationType,
    EquipmentMovement,
    MovementType,
    ReturnCondition,
)
from apps.inventory.models import Equipment, EquipmentStatus, Location, LocationType
from apps.notifications.models import NotificationLevel
from apps.notifications.services import create_notification


def generate_transaction_number() -> str:
    date_prefix = timezone.localdate().strftime("%Y%m%d")
    return f"BR-{date_prefix}-{uuid.uuid4().hex[:8].upper()}"


@transaction.atomic
def checkout_equipment(
    *,
    actor: User,
    borrower: User,
    items: list[dict[str, Any]],
    purpose: str,
    due_at: Any,
    destination_type: str,
    destination_location: Location | None,
    external_destination: str,
    notes: str,
) -> BorrowTransaction:
    if not items:
        raise ValidationError({"items": "Select at least one device."})
    equipment_ids = [item["equipment"].id for item in items]
    if len(equipment_ids) != len(set(equipment_ids)):
        raise ValidationError({"items": "The same device cannot be selected twice."})

    if destination_type == DestinationType.INSIDE_LAB:
        if destination_location is None or not destination_location.is_active:
            raise ValidationError({"destination_location": "Select an active lab location."})
        if destination_location.location_type not in {LocationType.LAB, LocationType.STORAGE}:
            raise ValidationError({"destination_location": "Select a lab or storage location."})
        external_destination = ""
    elif not external_destination.strip():
        raise ValidationError({"external_destination": "Enter the outside destination."})
    else:
        destination_location = None

    locked_equipment = {
        item.id: item
        for item in Equipment.objects.select_for_update()
        .select_related("current_location", "current_custodian")
        .filter(id__in=equipment_ids)
    }
    if len(locked_equipment) != len(equipment_ids):
        raise ValidationError({"items": "One or more selected devices no longer exist."})

    unavailable = [
        item.equipment_id
        for item in locked_equipment.values()
        if item.archived_at is not None or item.status != EquipmentStatus.AVAILABLE
    ]
    if unavailable:
        raise ValidationError(
            {"items": f"Unavailable equipment: {', '.join(sorted(unavailable))}."}
        )

    borrow_transaction = BorrowTransaction.objects.create(
        transaction_number=generate_transaction_number(),
        borrower=borrower,
        issued_by=actor,
        purpose=purpose,
        destination_type=destination_type,
        destination_location=destination_location,
        external_destination=external_destination.strip(),
        checked_out_at=timezone.now(),
        due_at=due_at,
        notes=notes,
    )

    for item_data in items:
        equipment = locked_equipment[item_data["equipment"].id]
        from_location = equipment.current_location
        from_external_location = equipment.current_external_location
        from_custodian = equipment.current_custodian
        BorrowTransactionItem.objects.create(
            transaction=borrow_transaction,
            equipment=equipment,
            checkout_condition=item_data.get("checkout_condition", ""),
        )
        EquipmentMovement.objects.create(
            equipment=equipment,
            movement_type=MovementType.CHECKOUT,
            transaction=borrow_transaction,
            from_location=from_location,
            to_location=destination_location,
            from_external_location=from_external_location,
            to_external_location=external_destination.strip(),
            from_custodian=from_custodian,
            to_custodian=borrower,
            moved_by=actor,
            notes=purpose,
        )
        equipment.status = EquipmentStatus.CHECKED_OUT
        equipment.current_custodian = borrower
        equipment.current_location = destination_location
        equipment.current_external_location = external_destination.strip()
        equipment.updated_by = actor
        equipment.save()
        record_audit(
            actor=actor,
            action="equipment.checked_out",
            entity_type="equipment",
            entity_id=equipment.id,
            changes={
                "transaction_number": borrow_transaction.transaction_number,
                "borrower": borrower.email,
            },
        )

    record_audit(
        actor=actor,
        action="custody.checkout",
        entity_type="borrow_transaction",
        entity_id=borrow_transaction.id,
        changes={"equipment_count": len(items), "borrower": borrower.email},
    )
    create_notification(
        recipient=borrower,
        level=NotificationLevel.INFO,
        title="Equipment checked out",
        message=f"{len(items)} device(s) are now assigned to you until {due_at:%Y-%m-%d %H:%M}.",
        link="/borrow-return",
        source_type="borrow_transaction",
        source_id=borrow_transaction.id,
    )
    return borrow_transaction


@transaction.atomic
def return_equipment(
    *,
    actor: User,
    borrow_transaction: BorrowTransaction,
    items: list[dict[str, Any]],
    return_location: Location,
) -> BorrowTransaction:
    if not return_location.is_active or return_location.location_type not in {
        LocationType.LAB,
        LocationType.STORAGE,
    }:
        raise ValidationError({"return_location": "Select an active lab or storage location."})
    if not items:
        raise ValidationError({"items": "Select at least one device to return."})

    locked_transaction = BorrowTransaction.objects.select_for_update().get(pk=borrow_transaction.pk)
    item_ids = [item["item_id"] for item in items]
    if len(item_ids) != len(set(item_ids)):
        raise ValidationError({"items": "The same transaction item cannot be returned twice."})
    locked_items = {
        item.id: item
        for item in BorrowTransactionItem.objects.select_for_update()
        .select_related("equipment")
        .filter(id__in=item_ids, transaction=locked_transaction)
    }
    if len(locked_items) != len(item_ids):
        raise ValidationError({"items": "One or more return items are invalid."})
    already_returned = [
        item.equipment.equipment_id
        for item in locked_items.values()
        if item.returned_at is not None
    ]
    if already_returned:
        raise ValidationError(
            {"items": f"Already returned: {', '.join(sorted(already_returned))}."}
        )

    equipment_by_id = {
        item.id: item
        for item in Equipment.objects.select_for_update().filter(
            id__in=[borrow_item.equipment_id for borrow_item in locked_items.values()]
        )
    }
    returned_at = timezone.now()
    for item_data in items:
        borrow_item = locked_items[item_data["item_id"]]
        equipment = equipment_by_id[borrow_item.equipment_id]
        return_condition = item_data["return_condition"]
        borrow_item.returned_at = returned_at
        borrow_item.return_location = return_location
        borrow_item.return_condition = return_condition
        borrow_item.return_notes = item_data.get("return_notes", "")
        borrow_item.received_by = actor
        borrow_item.save()

        EquipmentMovement.objects.create(
            equipment=equipment,
            movement_type=MovementType.RETURN,
            transaction=locked_transaction,
            from_location=equipment.current_location,
            to_location=return_location,
            from_external_location=equipment.current_external_location,
            from_custodian=equipment.current_custodian,
            to_custodian=None,
            moved_by=actor,
            notes=item_data.get("return_notes", ""),
        )
        if return_condition == ReturnCondition.DAMAGED:
            equipment.status = EquipmentStatus.DAMAGED
        elif return_condition == ReturnCondition.NEEDS_INSPECTION:
            equipment.status = EquipmentStatus.UNDER_MAINTENANCE
        else:
            equipment.status = EquipmentStatus.AVAILABLE
        equipment.current_location = return_location
        equipment.current_external_location = ""
        equipment.current_custodian = None
        equipment.updated_by = actor
        equipment.save()
        record_audit(
            actor=actor,
            action="equipment.returned",
            entity_type="equipment",
            entity_id=equipment.id,
            changes={
                "transaction_number": locked_transaction.transaction_number,
                "condition": return_condition,
            },
        )

    remaining_items = locked_transaction.items.filter(returned_at__isnull=True).count()
    locked_transaction.status = (
        BorrowStatus.RETURNED if remaining_items == 0 else BorrowStatus.PARTIALLY_RETURNED
    )
    locked_transaction.save()
    record_audit(
        actor=actor,
        action="custody.return",
        entity_type="borrow_transaction",
        entity_id=locked_transaction.id,
        changes={"returned_count": len(items), "remaining_count": remaining_items},
    )
    create_notification(
        recipient=locked_transaction.borrower,
        level=NotificationLevel.SUCCESS,
        title="Equipment return recorded",
        message=(
            f"{len(items)} device(s) were returned. "
            f"{remaining_items} device(s) remain assigned to you."
        ),
        link="/borrow-return",
        source_type="borrow_transaction",
        source_id=locked_transaction.id,
    )
    return locked_transaction
