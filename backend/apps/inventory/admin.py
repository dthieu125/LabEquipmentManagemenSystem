from django.contrib import admin

from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldOption,
    Equipment,
    EquipmentCategory,
    EquipmentCustomValue,
    Location,
)


class CustomFieldOptionInline(admin.TabularInline):
    model = CustomFieldOption
    extra = 0


@admin.register(EquipmentCategory)
class EquipmentCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active", "updated_at")
    search_fields = ("code", "name")
    list_filter = ("is_active",)


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location_type", "parent", "is_active")
    search_fields = ("code", "name")
    list_filter = ("location_type", "is_active")


@admin.register(CustomFieldDefinition)
class CustomFieldDefinitionAdmin(admin.ModelAdmin):
    list_display = ("field_key", "label", "field_type", "scope", "category", "is_active")
    search_fields = ("field_key", "label")
    list_filter = ("field_type", "scope", "is_active")
    inlines = (CustomFieldOptionInline,)


class EquipmentCustomValueInline(admin.TabularInline):
    model = EquipmentCustomValue
    extra = 0


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = (
        "equipment_id",
        "name",
        "category",
        "status",
        "current_location",
        "updated_at",
    )
    search_fields = ("equipment_id", "name", "serial_number", "manufacturer", "model")
    list_filter = ("status", "category", "current_location")
    readonly_fields = ("version", "archived_at", "created_at", "updated_at")
    inlines = (EquipmentCustomValueInline,)
