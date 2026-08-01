from decimal import Decimal
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.common.models import TimeStampedModel, UUIDModel
from apps.inventory.models import Equipment, EquipmentStatus


class ServiceStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class CalibrationResult(models.TextChoices):
    PASSED = "passed", "Passed"
    FAILED = "failed", "Failed"
    LIMITED = "limited", "Limited Use"


class CalibrationRecord(UUIDModel, TimeStampedModel):
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="calibration_records",
    )
    status = models.CharField(
        max_length=20,
        choices=ServiceStatus.choices,
        default=ServiceStatus.SCHEDULED,
        db_index=True,
    )
    previous_equipment_status = models.CharField(
        max_length=30,
        choices=EquipmentStatus.choices,
        blank=True,
    )
    scheduled_date = models.DateField(db_index=True)
    performed_at = models.DateTimeField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True, db_index=True)
    result = models.CharField(max_length=20, choices=CalibrationResult.choices, blank=True)
    provider = models.CharField(max_length=180, blank=True)
    certificate_number = models.CharField(max_length=120, blank=True, db_index=True)
    certificate_file = models.FileField(upload_to="servicing/calibration/%Y/%m/%d/", blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_calibration_records",
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completed_calibration_records",
    )

    class Meta:
        ordering = ("scheduled_date", "equipment__equipment_id")
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("status", "scheduled_date")),
            models.Index(fields=("equipment", "-scheduled_date")),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=(
                    Q(status=ServiceStatus.COMPLETED, performed_at__isnull=False)
                    | ~Q(status=ServiceStatus.COMPLETED)
                ),
                name="completed_calibration_has_performed_at",
            )
        ]

    @property
    def is_overdue(self) -> bool:
        return self.status in {ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS} and (
            self.scheduled_date < timezone.localdate()
        )

    def __str__(self) -> str:
        return f"{self.equipment.equipment_id} calibration {self.scheduled_date}"


class MaintenanceType(models.TextChoices):
    PREVENTIVE = "preventive", "Preventive"
    CORRECTIVE = "corrective", "Corrective"
    INSPECTION = "inspection", "Inspection"


class MaintenanceRecord(UUIDModel, TimeStampedModel):
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="maintenance_records",
    )
    maintenance_type = models.CharField(max_length=20, choices=MaintenanceType.choices)
    status = models.CharField(
        max_length=20,
        choices=ServiceStatus.choices,
        default=ServiceStatus.SCHEDULED,
        db_index=True,
    )
    previous_equipment_status = models.CharField(
        max_length=30,
        choices=EquipmentStatus.choices,
        blank=True,
    )
    title = models.CharField(max_length=180)
    description = models.TextField()
    scheduled_date = models.DateField(db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_maintenance_records",
    )
    vendor = models.CharField(max_length=180, blank=True)
    resolution = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    return_to_service = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_maintenance_records",
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completed_maintenance_records",
    )

    class Meta:
        ordering = ("scheduled_date", "equipment__equipment_id")
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("status", "scheduled_date")),
            models.Index(fields=("equipment", "-scheduled_date")),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(condition=Q(cost__gte=0), name="maintenance_cost_non_negative"),
            models.CheckConstraint(
                condition=(
                    Q(status=ServiceStatus.COMPLETED, completed_at__isnull=False)
                    | ~Q(status=ServiceStatus.COMPLETED)
                ),
                name="completed_maintenance_has_completed_at",
            ),
        ]

    @property
    def is_overdue(self) -> bool:
        return self.status in {ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS} and (
            self.scheduled_date < timezone.localdate()
        )

    def __str__(self) -> str:
        return f"{self.equipment.equipment_id}: {self.title}"
