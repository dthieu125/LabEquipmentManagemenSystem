import re
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from rest_framework import serializers

from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldOption,
    CustomFieldScope,
    CustomFieldType,
    Equipment,
    EquipmentCategory,
    EquipmentCustomValue,
    EquipmentStatus,
    Location,
)


class EquipmentCategorySerializer(serializers.ModelSerializer[EquipmentCategory]):
    equipment_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = EquipmentCategory
        fields = (
            "id",
            "code",
            "name",
            "description",
            "is_active",
            "equipment_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return value.strip().upper()


class LocationSerializer(serializers.ModelSerializer[Location]):
    parent_name = serializers.CharField(source="parent.name", read_only=True)
    equipment_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Location
        fields = (
            "id",
            "code",
            "name",
            "location_type",
            "parent",
            "parent_name",
            "description",
            "is_active",
            "equipment_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return value.strip().upper()

    def validate_parent(self, value: Location | None) -> Location | None:
        current = value
        while self.instance is not None and current is not None:
            if current.pk == self.instance.pk:
                raise serializers.ValidationError("A location hierarchy cannot contain a cycle.")
            current = current.parent
        return value


class CustomFieldOptionSerializer(serializers.ModelSerializer[CustomFieldOption]):
    class Meta:
        model = CustomFieldOption
        fields = ("id", "value", "label", "display_order", "is_active")
        read_only_fields = ("id",)


class CustomFieldDefinitionSerializer(serializers.ModelSerializer[CustomFieldDefinition]):
    options = CustomFieldOptionSerializer(many=True, required=False)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = CustomFieldDefinition
        fields = (
            "id",
            "field_key",
            "label",
            "field_type",
            "scope",
            "category",
            "category_name",
            "required",
            "unit",
            "description",
            "validation_rules",
            "display_order",
            "is_reusable",
            "is_active",
            "options",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_field_key(self, value: str) -> str:
        return value.strip().lower()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        scope = attrs.get("scope", getattr(self.instance, "scope", CustomFieldScope.GLOBAL))
        category = attrs.get("category", getattr(self.instance, "category", None))
        field_type = attrs.get("field_type", getattr(self.instance, "field_type", None))
        options = attrs.get("options")

        if scope == CustomFieldScope.CATEGORY and category is None:
            raise serializers.ValidationError(
                {"category": "Category-scoped fields require a category."}
            )
        if scope == CustomFieldScope.GLOBAL and category is not None:
            raise serializers.ValidationError(
                {"category": "Global fields cannot target a category."}
            )
        if options and field_type not in {
            CustomFieldType.SELECT,
            CustomFieldType.MULTI_SELECT,
        }:
            raise serializers.ValidationError(
                {"options": "Options are only valid for dropdown and multi-select fields."}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> CustomFieldDefinition:
        options = validated_data.pop("options", [])
        definition = super().create(validated_data)
        self._sync_options(definition, options)
        return definition

    @transaction.atomic
    def update(
        self,
        instance: CustomFieldDefinition,
        validated_data: dict[str, Any],
    ) -> CustomFieldDefinition:
        options = validated_data.pop("options", None)
        definition = super().update(instance, validated_data)
        if options is not None:
            self._sync_options(definition, options)
        return definition

    def _sync_options(
        self,
        definition: CustomFieldDefinition,
        options: list[dict[str, Any]],
    ) -> None:
        existing = {option.value: option for option in definition.options.all()}
        submitted_values: set[str] = set()
        for option_data in options:
            option_value = str(option_data["value"])
            submitted_values.add(option_value)
            option = existing.get(option_value)
            if option is None:
                CustomFieldOption.objects.create(
                    field_definition=definition,
                    **option_data,
                )
            else:
                for field_name, field_value in option_data.items():
                    setattr(option, field_name, field_value)
                option.save()
        definition.options.exclude(value__in=submitted_values).update(is_active=False)


def available_custom_fields(category: EquipmentCategory) -> QuerySet[CustomFieldDefinition]:
    return (
        CustomFieldDefinition.objects.filter(is_active=True)
        .filter(
            Q(scope=CustomFieldScope.GLOBAL)
            | Q(category=category)
            | Q(scope=CustomFieldScope.AD_HOC, category__isnull=True)
        )
        .prefetch_related("options")
    )


def validate_custom_value(definition: CustomFieldDefinition, value: Any) -> Any:
    if value in (None, ""):
        if definition.required:
            raise serializers.ValidationError("This field is required.")
        return None

    field_type = definition.field_type
    rules: Mapping[str, Any] = definition.validation_rules or {}
    try:
        if field_type in {CustomFieldType.TEXT, CustomFieldType.LONG_TEXT, CustomFieldType.FILE}:
            min_length = rules.get("min_length")
            max_length = rules.get("max_length")
            field_options: dict[str, Any] = {"allow_blank": not definition.required}
            if min_length is not None:
                field_options["min_length"] = int(min_length)
            if max_length is not None:
                field_options["max_length"] = int(max_length)
            parsed = serializers.CharField(**field_options).to_internal_value(value)
            pattern = rules.get("pattern")
            if pattern and re.fullmatch(str(pattern), parsed) is None:
                raise serializers.ValidationError("Value does not match the required format.")
            return parsed
        if field_type == CustomFieldType.NUMBER:
            if isinstance(value, bool):
                raise serializers.ValidationError("Enter a valid number.")
            parsed_number = Decimal(str(value))
            if "min" in rules and parsed_number < Decimal(str(rules["min"])):
                raise serializers.ValidationError(f"Value must be at least {rules['min']}.")
            if "max" in rules and parsed_number > Decimal(str(rules["max"])):
                raise serializers.ValidationError(f"Value must be at most {rules['max']}.")
            return parsed_number
        if field_type == CustomFieldType.DATE:
            return serializers.DateField().to_internal_value(value)
        if field_type == CustomFieldType.DATETIME:
            return serializers.DateTimeField().to_internal_value(value)
        if field_type == CustomFieldType.BOOLEAN:
            return serializers.BooleanField().to_internal_value(value)
        if field_type == CustomFieldType.URL:
            return serializers.URLField().to_internal_value(value)
        if field_type == CustomFieldType.EMAIL:
            return serializers.EmailField().to_internal_value(value)
        if field_type in {CustomFieldType.SELECT, CustomFieldType.MULTI_SELECT}:
            active_options = {
                option.value for option in definition.options.all() if option.is_active
            }
            selected_values = value if isinstance(value, list) else [value]
            if field_type == CustomFieldType.MULTI_SELECT and not isinstance(value, list):
                raise serializers.ValidationError("Enter a list of selected values.")
            invalid = set(selected_values) - active_options
            if invalid:
                raise serializers.ValidationError(
                    f"Unknown option(s): {', '.join(sorted(str(item) for item in invalid))}."
                )
            return selected_values if field_type == CustomFieldType.MULTI_SELECT else value
    except (InvalidOperation, TypeError, ValueError):
        raise serializers.ValidationError("Enter a valid value.") from None
    return value


class CustomFieldsField(serializers.DictField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(child=serializers.JSONField(allow_null=True), required=False, **kwargs)

    def get_attribute(self, instance: Equipment) -> Any:
        return instance

    def to_representation(self, value: Any) -> dict[str, Any]:
        if not isinstance(value, Equipment):
            return {}
        return {
            item.field_definition.field_key: item.get_typed_value()
            for item in value.custom_values.all()
        }


class EquipmentSerializer(serializers.ModelSerializer[Equipment]):
    category_name = serializers.CharField(source="category.name", read_only=True)
    location_name = serializers.SerializerMethodField()
    location_type = serializers.SerializerMethodField()
    custodian_name = serializers.CharField(source="current_custodian.display_name", read_only=True)
    custodian_email = serializers.EmailField(source="current_custodian.email", read_only=True)
    custom_fields = CustomFieldsField()

    class Meta:
        model = Equipment
        fields = (
            "id",
            "equipment_id",
            "name",
            "category",
            "category_name",
            "manufacturer",
            "model",
            "serial_number",
            "status",
            "current_location",
            "current_external_location",
            "location_name",
            "location_type",
            "current_custodian",
            "current_external_location",
            "custodian_name",
            "custodian_email",
            "description",
            "condition_notes",
            "custom_fields",
            "version",
            "archived_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "current_custodian",
            "version",
            "archived_at",
            "created_at",
            "updated_at",
        )

    def validate_equipment_id(self, value: str) -> str:
        normalized = value.strip().upper()
        if re.fullmatch(r"[A-Z0-9][A-Z0-9._/-]*", normalized) is None:
            raise serializers.ValidationError(
                "Use letters, numbers, dots, underscores, slashes, or hyphens."
            )
        if self.instance is not None and normalized != self.instance.equipment_id:
            raise serializers.ValidationError("Equipment ID cannot be changed after creation.")
        return normalized

    def get_location_name(self, instance: Equipment) -> str | None:
        if instance.current_location is not None:
            return instance.current_location.name
        return instance.current_external_location or None

    def get_location_type(self, instance: Equipment) -> str | None:
        if instance.current_location is not None:
            return instance.current_location.location_type
        return "external" if instance.current_external_location else None

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        category = attrs.get("category") or getattr(self.instance, "category", None)
        location = attrs.get("current_location")
        if category is None:
            return attrs
        if not category.is_active:
            raise serializers.ValidationError({"category": "Select an active category."})
        if location is not None and not location.is_active:
            raise serializers.ValidationError({"current_location": "Select an active location."})
        requested_status = attrs.get("status")
        if requested_status == EquipmentStatus.CHECKED_OUT and (
            self.instance is None or self.instance.status != EquipmentStatus.CHECKED_OUT
        ):
            raise serializers.ValidationError(
                {"status": "Use the checkout workflow to mark equipment as checked out."}
            )
        if self.instance is not None and self.instance.status == EquipmentStatus.CHECKED_OUT:
            if requested_status is not None and requested_status != EquipmentStatus.CHECKED_OUT:
                raise serializers.ValidationError(
                    {"status": "Use the return workflow to change checked-out equipment."}
                )
            if "current_location" in attrs:
                raise serializers.ValidationError(
                    {"current_location": "Use the custody workflow to move checked-out equipment."}
                )

        submitted = attrs.get("custom_fields", {})
        definitions = {item.field_key: item for item in available_custom_fields(category)}
        errors: dict[str, Any] = {}
        unknown = set(submitted) - set(definitions)
        for field_key in unknown:
            errors[field_key] = "This custom field is not available for the selected category."

        if self.instance is None:
            for field_key, definition in definitions.items():
                if definition.required and field_key not in submitted:
                    errors[field_key] = "This field is required."

        parsed_values: dict[str, Any] = {}
        for field_key, raw_value in submitted.items():
            value_definition = definitions.get(field_key)
            if value_definition is None:
                continue
            try:
                parsed_values[field_key] = validate_custom_value(value_definition, raw_value)
            except serializers.ValidationError as exc:
                errors[field_key] = exc.detail
        if errors:
            raise serializers.ValidationError({"custom_fields": errors})
        attrs["custom_fields"] = parsed_values
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> Equipment:
        custom_fields = validated_data.pop("custom_fields", {})
        equipment = super().create(validated_data)
        self._save_custom_fields(equipment, custom_fields)
        return equipment

    @transaction.atomic
    def update(self, instance: Equipment, validated_data: dict[str, Any]) -> Equipment:
        custom_fields = validated_data.pop("custom_fields", None)
        equipment = super().update(instance, validated_data)
        if custom_fields is not None:
            self._save_custom_fields(equipment, custom_fields)
        return equipment

    def _save_custom_fields(self, equipment: Equipment, values: dict[str, Any]) -> None:
        definitions = {item.field_key: item for item in available_custom_fields(equipment.category)}
        for field_key, raw_value in values.items():
            definition = definitions[field_key]
            if raw_value is None:
                EquipmentCustomValue.objects.filter(
                    equipment=equipment,
                    field_definition=definition,
                ).delete()
                continue
            custom_value, _ = EquipmentCustomValue.objects.get_or_create(
                equipment=equipment,
                field_definition=definition,
            )
            custom_value.set_typed_value(raw_value)
            custom_value.save()
