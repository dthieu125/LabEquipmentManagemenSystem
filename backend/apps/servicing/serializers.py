from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.servicing.models import (
    CalibrationRecord,
    CalibrationResult,
    MaintenanceRecord,
)


class CalibrationRecordSerializer(serializers.ModelSerializer[CalibrationRecord]):
    equipment_id = serializers.CharField(source="equipment.equipment_id", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    completed_by_email = serializers.EmailField(source="completed_by.email", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = CalibrationRecord
        fields = (
            "id",
            "equipment",
            "equipment_id",
            "equipment_name",
            "status",
            "previous_equipment_status",
            "scheduled_date",
            "performed_at",
            "next_due_date",
            "result",
            "provider",
            "certificate_number",
            "certificate_file",
            "notes",
            "created_by",
            "created_by_email",
            "completed_by",
            "completed_by_email",
            "is_overdue",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "previous_equipment_status",
            "performed_at",
            "next_due_date",
            "result",
            "provider",
            "certificate_number",
            "certificate_file",
            "notes",
            "created_by",
            "completed_by",
            "created_at",
            "updated_at",
        )


class CompleteCalibrationSerializer(serializers.Serializer[Any]):
    result = serializers.ChoiceField(choices=CalibrationResult.choices)
    next_due_date = serializers.DateField(required=False, allow_null=True, default=None)
    provider = serializers.CharField(required=False, allow_blank=True, default="")
    certificate_number = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class MaintenanceRecordSerializer(serializers.ModelSerializer[MaintenanceRecord]):
    equipment_id = serializers.CharField(source="equipment.equipment_id", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    technician_email = serializers.EmailField(source="technician.email", read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    completed_by_email = serializers.EmailField(source="completed_by.email", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = (
            "id",
            "equipment",
            "equipment_id",
            "equipment_name",
            "maintenance_type",
            "status",
            "previous_equipment_status",
            "title",
            "description",
            "scheduled_date",
            "started_at",
            "completed_at",
            "technician",
            "technician_email",
            "vendor",
            "resolution",
            "cost",
            "return_to_service",
            "created_by",
            "created_by_email",
            "completed_by",
            "completed_by_email",
            "is_overdue",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "previous_equipment_status",
            "started_at",
            "completed_at",
            "vendor",
            "resolution",
            "cost",
            "return_to_service",
            "created_by",
            "completed_by",
            "created_at",
            "updated_at",
        )


class CompleteMaintenanceSerializer(serializers.Serializer[Any]):
    resolution = serializers.CharField()
    vendor = serializers.CharField(required=False, allow_blank=True, default="")
    cost = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        default=Decimal("0"),
    )
    return_to_service = serializers.BooleanField(default=True)
