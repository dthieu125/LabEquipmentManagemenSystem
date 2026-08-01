import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldScope,
    CustomFieldType,
    Equipment,
    EquipmentCategory,
    Location,
)


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db) -> User:  # type: ignore[no-untyped-def]
    return User.objects.create_superuser(email="user@example.com", password="test-password")


@pytest.fixture
def borrower(db) -> User:  # type: ignore[no-untyped-def]
    return User.objects.create_user(
        email="borrower@example.com",
        password="test-password",
        display_name="Alex Borrower",
    )


@pytest.fixture
def category(db) -> EquipmentCategory:  # type: ignore[no-untyped-def]
    return EquipmentCategory.objects.create(code="POWER", name="Power Supplies")


@pytest.fixture
def location(db) -> Location:  # type: ignore[no-untyped-def]
    return Location.objects.create(code="LAB-A", name="Lab A")


@pytest.fixture
def custom_field(db, category: EquipmentCategory) -> CustomFieldDefinition:  # type: ignore[no-untyped-def]
    return CustomFieldDefinition.objects.create(
        field_key="part_number",
        label="Part Number",
        field_type=CustomFieldType.TEXT,
        scope=CustomFieldScope.CATEGORY,
        category=category,
        required=True,
    )


@pytest.fixture
def equipment(
    db: None,
    category: EquipmentCategory,
    location: Location,
    user: User,
) -> Equipment:
    return Equipment.objects.create(
        equipment_id="PSU-0001",
        name="DC Power Supply",
        category=category,
        current_location=location,
        created_by=user,
        updated_by=user,
    )


@pytest.fixture
def second_equipment(
    db: None,
    category: EquipmentCategory,
    location: Location,
    user: User,
) -> Equipment:
    return Equipment.objects.create(
        equipment_id="OSC-0002",
        name="Digital Oscilloscope",
        category=category,
        current_location=location,
        created_by=user,
        updated_by=user,
    )
