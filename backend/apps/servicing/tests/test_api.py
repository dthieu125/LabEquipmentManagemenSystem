from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, User, UserRole
from apps.inventory.models import Equipment, EquipmentStatus
from apps.notifications.models import Notification
from apps.servicing.models import (
    CalibrationRecord,
    CalibrationResult,
    MaintenanceRecord,
    ServiceStatus,
)
from apps.servicing.tasks import send_servicing_reminders


@pytest.mark.django_db
def test_calibration_workflow_updates_equipment_status(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    api_client.force_authenticate(user=user)
    scheduled_date = timezone.localdate() + timedelta(days=3)

    created = api_client.post(
        reverse("servicing:calibration-list"),
        {"equipment": str(equipment.id), "scheduled_date": str(scheduled_date)},
        format="json",
    )
    started = api_client.post(
        reverse("servicing:calibration-start", args=(created.json()["id"],)),
        format="json",
    )
    equipment.refresh_from_db()

    assert created.status_code == 201, created.json()
    assert started.status_code == 200, started.json()
    assert started.json()["status"] == ServiceStatus.IN_PROGRESS
    assert equipment.status == EquipmentStatus.CALIBRATION

    completed = api_client.post(
        reverse("servicing:calibration-complete", args=(created.json()["id"],)),
        {
            "result": CalibrationResult.PASSED,
            "next_due_date": str(scheduled_date + timedelta(days=365)),
            "provider": "Accredited Calibration Lab",
            "certificate_number": "CERT-1001",
            "notes": "Within tolerance",
        },
        format="json",
    )
    equipment.refresh_from_db()

    assert completed.status_code == 200, completed.json()
    assert completed.json()["result"] == CalibrationResult.PASSED
    assert equipment.status == EquipmentStatus.AVAILABLE
    assert Notification.objects.filter(recipient=user, title="Calibration completed").exists()


@pytest.mark.django_db
def test_cancel_in_progress_work_restores_previous_equipment_status(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    equipment.status = EquipmentStatus.DAMAGED
    equipment.save()
    record = MaintenanceRecord.objects.create(
        equipment=equipment,
        maintenance_type="corrective",
        title="Repair output stage",
        description="Output is unstable",
        scheduled_date=timezone.localdate(),
        created_by=user,
    )
    api_client.force_authenticate(user=user)

    started = api_client.post(reverse("servicing:maintenance-start", args=(record.id,)))
    cancelled = api_client.post(reverse("servicing:maintenance-cancel", args=(record.id,)))
    equipment.refresh_from_db()

    assert started.status_code == 200
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == ServiceStatus.CANCELLED
    assert equipment.status == EquipmentStatus.DAMAGED


@pytest.mark.django_db
def test_maintenance_completion_can_hold_equipment_out_of_service(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    api_client.force_authenticate(user=user)
    created = api_client.post(
        reverse("servicing:maintenance-list"),
        {
            "equipment": str(equipment.id),
            "maintenance_type": "preventive",
            "title": "Annual inspection",
            "description": "Inspect internal components",
            "scheduled_date": str(timezone.localdate()),
        },
        format="json",
    )
    api_client.post(reverse("servicing:maintenance-start", args=(created.json()["id"],)))
    completed = api_client.post(
        reverse("servicing:maintenance-complete", args=(created.json()["id"],)),
        {
            "resolution": "Inspection found a damaged connector.",
            "vendor": "Lab Service Partner",
            "cost": "125.50",
            "return_to_service": False,
        },
        format="json",
    )
    equipment.refresh_from_db()

    assert completed.status_code == 200, completed.json()
    assert completed.json()["return_to_service"] is False
    assert equipment.status == EquipmentStatus.DAMAGED


@pytest.mark.django_db
def test_calibration_create_requires_manage_permission(
    api_client: APIClient,
    borrower: User,
    equipment: Equipment,
) -> None:
    viewer = Role.objects.get(name="Viewer")
    UserRole.objects.create(user=borrower, role=viewer)
    api_client.force_authenticate(user=borrower)

    listing = api_client.get(reverse("servicing:calibration-list"))
    created = api_client.post(
        reverse("servicing:calibration-list"),
        {"equipment": str(equipment.id), "scheduled_date": str(timezone.localdate())},
        format="json",
    )

    assert listing.status_code == 200
    assert created.status_code == 403


@pytest.mark.django_db
def test_daily_reminder_task_notifies_managers_once(
    borrower: User,
    equipment: Equipment,
    user: User,
) -> None:
    technician = Role.objects.get(name="Technician")
    UserRole.objects.create(user=borrower, role=technician)
    record = CalibrationRecord.objects.create(
        equipment=equipment,
        scheduled_date=timezone.localdate() + timedelta(days=7),
        created_by=user,
    )

    first = send_servicing_reminders()
    second = send_servicing_reminders()

    assert first["calibration_notifications"] >= 1
    assert second == {"calibration_notifications": 0, "maintenance_notifications": 0}
    assert (
        Notification.objects.filter(
            recipient=borrower,
            source_type="calibration_reminder",
            source_id=str(record.id),
        ).count()
        == 1
    )
