from django.contrib import admin

from apps.servicing.models import CalibrationRecord, MaintenanceRecord


@admin.register(CalibrationRecord)
class CalibrationRecordAdmin(admin.ModelAdmin):
    list_display = (
        "equipment",
        "scheduled_date",
        "status",
        "result",
        "next_due_date",
        "provider",
    )
    list_filter = ("status", "result", "scheduled_date", "next_due_date")
    search_fields = (
        "equipment__equipment_id",
        "equipment__name",
        "provider",
        "certificate_number",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "equipment",
        "title",
        "maintenance_type",
        "scheduled_date",
        "status",
        "technician",
    )
    list_filter = ("status", "maintenance_type", "scheduled_date", "return_to_service")
    search_fields = (
        "equipment__equipment_id",
        "equipment__name",
        "title",
        "vendor",
        "technician__email",
    )
    readonly_fields = ("created_at", "updated_at")
