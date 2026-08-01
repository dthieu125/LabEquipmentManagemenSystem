from decimal import Decimal
from typing import Any, ClassVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.common.models import TimeStampedModel, UUIDModel


class EquipmentStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    CHECKED_OUT = "checked_out", "Checked Out"
    RESERVED = "reserved", "Reserved"
    UNDER_MAINTENANCE = "under_maintenance", "Under Maintenance"
    CALIBRATION = "calibration", "Calibration"
    DAMAGED = "damaged", "Damaged"
    LOST = "lost", "Lost"
    RETIRED = "retired", "Retired"
    ARCHIVED = "archived", "Archived"


class LocationType(models.TextChoices):
    LAB = "lab", "Lab"
    STORAGE = "storage", "Storage"
    EXTERNAL = "external", "External"
    SERVICE = "service", "Service Vendor"


class CustomFieldType(models.TextChoices):
    TEXT = "text", "Text"
    LONG_TEXT = "long_text", "Long Text"
    NUMBER = "number", "Number"
    DATE = "date", "Date"
    DATETIME = "datetime", "Date and Time"
    BOOLEAN = "boolean", "Boolean"
    SELECT = "select", "Dropdown"
    MULTI_SELECT = "multi_select", "Multi-select"
    URL = "url", "URL"
    EMAIL = "email", "Email"
    FILE = "file", "File"


class CustomFieldScope(models.TextChoices):
    GLOBAL = "global", "Global"
    CATEGORY = "category", "Category"
    AD_HOC = "ad_hoc", "Ad-hoc"


class EquipmentCategory(UUIDModel, TimeStampedModel):
    code = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)
        verbose_name_plural = "Equipment categories"

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class Location(UUIDModel, TimeStampedModel):
    code = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=150)
    location_type = models.CharField(
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.LAB,
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class CustomFieldDefinition(UUIDModel, TimeStampedModel):
    field_key = models.SlugField(max_length=80, unique=True)
    label = models.CharField(max_length=150)
    field_type = models.CharField(max_length=20, choices=CustomFieldType.choices)
    scope = models.CharField(
        max_length=20,
        choices=CustomFieldScope.choices,
        default=CustomFieldScope.GLOBAL,
    )
    category = models.ForeignKey(
        EquipmentCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="custom_field_definitions",
    )
    required = models.BooleanField(default=False)
    unit = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    validation_rules = models.JSONField(default=dict, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_reusable = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("display_order", "label")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=(
                    models.Q(scope=CustomFieldScope.GLOBAL, category__isnull=True)
                    | models.Q(scope=CustomFieldScope.CATEGORY, category__isnull=False)
                    | models.Q(scope=CustomFieldScope.AD_HOC)
                ),
                name="custom_field_scope_category_consistent",
            )
        ]

    def clean(self) -> None:
        if self.scope == CustomFieldScope.CATEGORY and self.category_id is None:
            raise ValidationError({"category": "Category-scoped fields require a category."})
        if self.scope == CustomFieldScope.GLOBAL and self.category_id is not None:
            raise ValidationError({"category": "Global fields cannot target a category."})

    def __str__(self) -> str:
        return self.label


class CustomFieldOption(UUIDModel):
    field_definition = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.CASCADE,
        related_name="options",
    )
    value = models.CharField(max_length=100)
    label = models.CharField(max_length=150)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("display_order", "label")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("field_definition", "value"),
                name="unique_custom_field_option_value",
            )
        ]

    def __str__(self) -> str:
        return self.label


class Equipment(UUIDModel, TimeStampedModel):
    equipment_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=200)
    category = models.ForeignKey(
        EquipmentCategory,
        on_delete=models.PROTECT,
        related_name="equipment",
    )
    manufacturer = models.CharField(max_length=150, blank=True, db_index=True)
    model = models.CharField(max_length=150, blank=True, db_index=True)
    serial_number = models.CharField(max_length=150, blank=True, db_index=True)
    status = models.CharField(
        max_length=30,
        choices=EquipmentStatus.choices,
        default=EquipmentStatus.AVAILABLE,
        db_index=True,
    )
    current_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="equipment",
        db_index=True,
    )
    current_external_location = models.CharField(max_length=250, blank=True, db_index=True)
    current_custodian = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custodied_equipment",
        db_index=True,
    )
    description = models.TextField(blank=True)
    condition_notes = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_equipment",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_equipment",
    )
    archived_at = models.DateTimeField(null=True, blank=True, db_index=True)
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archived_equipment",
    )

    class Meta:
        ordering = ("equipment_id",)
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("category", "status")),
            models.Index(fields=("current_location", "status")),
            models.Index(fields=("updated_at",)),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.pk and not self._state.adding:
            self.version += 1
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.equipment_id} — {self.name}"


class EquipmentCustomValue(UUIDModel, TimeStampedModel):
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name="custom_values",
    )
    field_definition = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.PROTECT,
        related_name="equipment_values",
    )
    text_value = models.TextField(null=True, blank=True)  # noqa: DJ001
    number_value = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    date_value = models.DateField(null=True, blank=True)
    datetime_value = models.DateTimeField(null=True, blank=True)
    boolean_value = models.BooleanField(null=True, blank=True)
    json_value = models.JSONField(null=True, blank=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("equipment", "field_definition"),
                name="unique_equipment_custom_value",
            )
        ]

    def clear_typed_values(self) -> None:
        self.text_value = None
        self.number_value = None
        self.date_value = None
        self.datetime_value = None
        self.boolean_value = None
        self.json_value = None

    def set_typed_value(self, value: Any) -> None:
        self.clear_typed_values()
        if value is None:
            return
        field_type = self.field_definition.field_type
        if field_type in {
            CustomFieldType.TEXT,
            CustomFieldType.LONG_TEXT,
            CustomFieldType.URL,
            CustomFieldType.EMAIL,
            CustomFieldType.FILE,
            CustomFieldType.SELECT,
        }:
            self.text_value = str(value)
        elif field_type == CustomFieldType.NUMBER:
            self.number_value = Decimal(str(value))
        elif field_type == CustomFieldType.DATE:
            self.date_value = value
        elif field_type == CustomFieldType.DATETIME:
            self.datetime_value = value
        elif field_type == CustomFieldType.BOOLEAN:
            self.boolean_value = bool(value)
        else:
            self.json_value = value

    def get_typed_value(self) -> Any:
        field_type = self.field_definition.field_type
        if field_type in {
            CustomFieldType.TEXT,
            CustomFieldType.LONG_TEXT,
            CustomFieldType.URL,
            CustomFieldType.EMAIL,
            CustomFieldType.FILE,
            CustomFieldType.SELECT,
        }:
            return self.text_value
        if field_type == CustomFieldType.NUMBER:
            return self.number_value
        if field_type == CustomFieldType.DATE:
            return self.date_value
        if field_type == CustomFieldType.DATETIME:
            return self.datetime_value
        if field_type == CustomFieldType.BOOLEAN:
            return self.boolean_value
        return self.json_value
