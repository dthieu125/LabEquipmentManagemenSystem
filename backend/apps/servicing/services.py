from typing import Any

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.common.services import record_audit
from apps.inventory.models import Equipment, EquipmentStatus
from apps.notifications.models import NotificationLevel
from apps.notifications.services import create_notification
from apps.servicing.models import (
    CalibrationRecord,
    CalibrationResult,
    MaintenanceRecord,
    ServiceStatus,
)


def _lock_serviceable_equipment(equipment_id: Any) -> Equipment:
    equipment = Equipment.objects.select_for_update().get(pk=equipment_id)
    if equipment.archived_at is not None:
        raise ValidationError("Archived equipment cannot enter a servicing workflow.")
    if equipment.status == EquipmentStatus.CHECKED_OUT:
        raise ValidationError("Return checked-out equipment before servicing it.")
    if equipment.status in {EquipmentStatus.LOST, EquipmentStatus.RETIRED}:
        raise ValidationError("Lost or retired equipment cannot enter a servicing workflow.")
    has_active_work = (
        CalibrationRecord.objects.filter(
            equipment=equipment,
            status=ServiceStatus.IN_PROGRESS,
        ).exists()
        or MaintenanceRecord.objects.filter(
            equipment=equipment,
            status=ServiceStatus.IN_PROGRESS,
        ).exists()
    )
    if has_active_work:
        raise ValidationError("Equipment already has servicing work in progress.")
    return equipment


@transaction.atomic
def start_calibration(*, record: CalibrationRecord, actor: User) -> CalibrationRecord:
    locked = CalibrationRecord.objects.select_for_update().get(pk=record.pk)
    if locked.status != ServiceStatus.SCHEDULED:
        raise ValidationError("Only scheduled calibration can be started.")
    equipment = _lock_serviceable_equipment(locked.equipment_id)
    locked.previous_equipment_status = equipment.status
    locked.status = ServiceStatus.IN_PROGRESS
    locked.save(update_fields=("previous_equipment_status", "status", "updated_at"))
    equipment.status = EquipmentStatus.CALIBRATION
    equipment.updated_by = actor
    equipment.save()
    record_audit(
        actor=actor,
        action="servicing.calibration_started",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={"calibration_record": str(locked.id)},
    )
    return locked


@transaction.atomic
def complete_calibration(
    *,
    record: CalibrationRecord,
    actor: User,
    result: str,
    next_due_date: Any,
    provider: str,
    certificate_number: str,
    notes: str,
) -> CalibrationRecord:
    locked = CalibrationRecord.objects.select_for_update().get(pk=record.pk)
    if locked.status != ServiceStatus.IN_PROGRESS:
        raise ValidationError("Only in-progress calibration can be completed.")
    equipment = Equipment.objects.select_for_update().get(pk=locked.equipment_id)
    locked.status = ServiceStatus.COMPLETED
    locked.performed_at = timezone.now()
    locked.result = result
    locked.next_due_date = next_due_date
    locked.provider = provider
    locked.certificate_number = certificate_number
    locked.notes = notes
    locked.completed_by = actor
    locked.save()
    equipment.status = (
        EquipmentStatus.DAMAGED if result == CalibrationResult.FAILED else EquipmentStatus.AVAILABLE
    )
    equipment.updated_by = actor
    equipment.save()
    record_audit(
        actor=actor,
        action="servicing.calibration_completed",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={
            "calibration_record": str(locked.id),
            "result": result,
            "next_due_date": str(next_due_date or ""),
        },
    )
    create_notification(
        recipient=actor,
        level=(
            NotificationLevel.WARNING
            if result == CalibrationResult.FAILED
            else NotificationLevel.SUCCESS
        ),
        title="Calibration completed",
        message=f"{equipment.equipment_id} calibration result: {result.replace('_', ' ')}.",
        link="/calibration",
        source_type="calibration_record",
        source_id=locked.id,
    )
    return locked


@transaction.atomic
def start_maintenance(*, record: MaintenanceRecord, actor: User) -> MaintenanceRecord:
    locked = MaintenanceRecord.objects.select_for_update().get(pk=record.pk)
    if locked.status != ServiceStatus.SCHEDULED:
        raise ValidationError("Only scheduled maintenance can be started.")
    equipment = _lock_serviceable_equipment(locked.equipment_id)
    locked.previous_equipment_status = equipment.status
    locked.status = ServiceStatus.IN_PROGRESS
    locked.started_at = timezone.now()
    locked.save(update_fields=("previous_equipment_status", "status", "started_at", "updated_at"))
    equipment.status = EquipmentStatus.UNDER_MAINTENANCE
    equipment.updated_by = actor
    equipment.save()
    record_audit(
        actor=actor,
        action="servicing.maintenance_started",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={"maintenance_record": str(locked.id)},
    )
    return locked


@transaction.atomic
def complete_maintenance(
    *,
    record: MaintenanceRecord,
    actor: User,
    resolution: str,
    vendor: str,
    cost: Any,
    return_to_service: bool,
) -> MaintenanceRecord:
    locked = MaintenanceRecord.objects.select_for_update().get(pk=record.pk)
    if locked.status != ServiceStatus.IN_PROGRESS:
        raise ValidationError("Only in-progress maintenance can be completed.")
    if not resolution.strip():
        raise ValidationError({"resolution": "Describe the completed work."})
    equipment = Equipment.objects.select_for_update().get(pk=locked.equipment_id)
    locked.status = ServiceStatus.COMPLETED
    locked.completed_at = timezone.now()
    locked.resolution = resolution
    locked.vendor = vendor
    locked.cost = cost
    locked.return_to_service = return_to_service
    locked.completed_by = actor
    locked.save()
    equipment.status = EquipmentStatus.AVAILABLE if return_to_service else EquipmentStatus.DAMAGED
    equipment.updated_by = actor
    equipment.save()
    record_audit(
        actor=actor,
        action="servicing.maintenance_completed",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={
            "maintenance_record": str(locked.id),
            "return_to_service": return_to_service,
        },
    )
    create_notification(
        recipient=actor,
        level=NotificationLevel.SUCCESS if return_to_service else NotificationLevel.WARNING,
        title="Maintenance completed",
        message=(
            f"{equipment.equipment_id} is {'available' if return_to_service else 'marked damaged'}."
        ),
        link="/maintenance",
        source_type="maintenance_record",
        source_id=locked.id,
    )
    return locked


@transaction.atomic
def cancel_service_record(
    *,
    record: CalibrationRecord | MaintenanceRecord,
    actor: User,
) -> CalibrationRecord | MaintenanceRecord:
    model = type(record)
    locked = model.objects.select_for_update().get(pk=record.pk)
    if locked.status not in {ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS}:
        raise ValidationError("Only scheduled or in-progress work can be cancelled.")
    was_in_progress = locked.status == ServiceStatus.IN_PROGRESS
    locked.status = ServiceStatus.CANCELLED
    locked.save(update_fields=("status", "updated_at"))
    equipment = Equipment.objects.select_for_update().get(pk=locked.equipment_id)
    if was_in_progress and equipment.status in {
        EquipmentStatus.CALIBRATION,
        EquipmentStatus.UNDER_MAINTENANCE,
    }:
        equipment.status = locked.previous_equipment_status or EquipmentStatus.AVAILABLE
        equipment.updated_by = actor
        equipment.save()
    record_audit(
        actor=actor,
        action="servicing.work_cancelled",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={"record_type": model.__name__, "record_id": str(locked.id)},
    )
    return locked
