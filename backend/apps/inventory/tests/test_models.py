from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldScope,
    CustomFieldType,
    Equipment,
    EquipmentCategory,
    EquipmentCustomValue,
)


@pytest.mark.django_db
def test_equipment_increments_version_on_update(equipment: Equipment) -> None:
    assert equipment.version == 1

    equipment.name = "Updated Power Supply"
    equipment.save()
    equipment.refresh_from_db()

    assert equipment.version == 2
    assert str(equipment) == "PSU-0001 — Updated Power Supply"


@pytest.mark.django_db
def test_typed_custom_values_round_trip(
    equipment: Equipment,
    category: EquipmentCategory,
) -> None:
    number_field = CustomFieldDefinition.objects.create(
        field_key="maximum_current",
        label="Maximum Current",
        field_type=CustomFieldType.NUMBER,
        scope=CustomFieldScope.CATEGORY,
        category=category,
    )
    date_field = CustomFieldDefinition.objects.create(
        field_key="next_calibration_date",
        label="Next Calibration Date",
        field_type=CustomFieldType.DATE,
        scope=CustomFieldScope.CATEGORY,
        category=category,
    )
    number_value = EquipmentCustomValue(
        equipment=equipment,
        field_definition=number_field,
    )
    number_value.set_typed_value("12.5")
    number_value.save()
    date_value = EquipmentCustomValue(
        equipment=equipment,
        field_definition=date_field,
    )
    date_value.set_typed_value(date(2027, 1, 31))
    date_value.save()

    assert number_value.get_typed_value() == Decimal("12.5")
    assert date_value.get_typed_value() == date(2027, 1, 31)


@pytest.mark.django_db
def test_global_custom_field_rejects_category(category: EquipmentCategory) -> None:
    definition = CustomFieldDefinition(
        field_key="invalid_global",
        label="Invalid Global",
        field_type=CustomFieldType.TEXT,
        scope=CustomFieldScope.GLOBAL,
        category=category,
    )

    with pytest.raises(ValidationError, match="Global fields cannot target a category"):
        definition.clean()


@pytest.mark.django_db
def test_category_custom_field_requires_category() -> None:
    definition = CustomFieldDefinition(
        field_key="invalid_category",
        label="Invalid Category",
        field_type=CustomFieldType.TEXT,
        scope=CustomFieldScope.CATEGORY,
    )

    with pytest.raises(ValidationError, match="require a category"):
        definition.clean()
