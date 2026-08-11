import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.common.models import AuditLog
from apps.inventory.models import (
    CustomFieldDefinition,
    Equipment,
    EquipmentCategory,
    EquipmentCustomValue,
    Location,
)


def authenticate(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)


@pytest.mark.django_db
def test_inventory_endpoints_require_authentication(api_client: APIClient) -> None:
    response = api_client.get(reverse("inventory:equipment-list"))

    assert response.status_code == 401


@pytest.mark.django_db
def test_create_equipment_with_typed_custom_fields(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
    location: Location,
    custom_field: CustomFieldDefinition,
) -> None:
    authenticate(api_client, user)
    response = api_client.post(
        reverse("inventory:equipment-list"),
        {
            "equipment_id": "psu-0042",
            "name": "Programmable DC Power Supply",
            "category": str(category.id),
            "manufacturer": "Example Instruments",
            "model": "PS-3005",
            "status": "available",
            "current_location": str(location.id),
            "custom_fields": {"part_number": "PN-3005-A"},
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    assert response.json()["equipment_id"] == "PSU-0042"
    assert response.json()["custom_fields"] == {"part_number": "PN-3005-A"}
    equipment = Equipment.objects.get(equipment_id="PSU-0042")
    assert equipment.created_by == user
    assert EquipmentCustomValue.objects.filter(equipment=equipment).count() == 1
    assert AuditLog.objects.filter(
        action="equipment.created",
        entity_id=str(equipment.id),
    ).exists()


@pytest.mark.django_db
def test_required_custom_field_is_validated(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
    custom_field: CustomFieldDefinition,
) -> None:
    authenticate(api_client, user)
    response = api_client.post(
        reverse("inventory:equipment-list"),
        {
            "equipment_id": "PSU-0043",
            "name": "Power Supply",
            "category": str(category.id),
        },
        format="json",
    )

    assert response.status_code == 400
    assert "part_number" in response.json()["custom_fields"]


@pytest.mark.django_db
def test_search_filter_and_statistics(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    authenticate(api_client, user)
    search_response = api_client.get(
        reverse("inventory:equipment-list"),
        {"search": "PSU-0001", "status": "available"},
    )
    statistics_response = api_client.get(reverse("inventory:equipment-statistics"))

    assert search_response.status_code == 200
    assert search_response.json()["count"] == 1
    assert statistics_response.json() == {
        "total": 1,
        "by_status": {"available": 1},
        "categories": 1,
    }


@pytest.mark.django_db
def test_equipment_page_size_is_client_selectable_and_bounded(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    Equipment.objects.bulk_create(
        [
            Equipment(equipment_id=f"PAGE-{index:04d}", name=f"Device {index}", category=category)
            for index in range(3)
        ]
    )

    response = api_client.get(reverse("inventory:equipment-list"), {"page_size": 2})

    assert response.status_code == 200
    assert response.json()["count"] == 3
    assert len(response.json()["results"]) == 2


@pytest.mark.django_db
def test_update_archive_and_restore_equipment(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    authenticate(api_client, user)
    detail_url = reverse("inventory:equipment-detail", args=(equipment.id,))
    update_response = api_client.patch(detail_url, {"name": "Updated PSU"}, format="json")
    archive_response = api_client.delete(detail_url)
    hidden_list_response = api_client.get(reverse("inventory:equipment-list"))
    restore_response = api_client.post(
        reverse("inventory:equipment-restore", args=(equipment.id,)),
        format="json",
    )

    assert update_response.status_code == 200
    assert update_response.json()["version"] == 2
    assert archive_response.status_code == 204
    assert hidden_list_response.json()["count"] == 0
    assert restore_response.status_code == 200
    assert restore_response.json()["status"] == "available"
    assert AuditLog.objects.filter(entity_id=str(equipment.id)).count() == 3


@pytest.mark.django_db
def test_category_location_and_custom_field_api(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    location_response = api_client.post(
        reverse("inventory:location-list"),
        {"code": "cab-01", "name": "Cabinet 01", "location_type": "storage"},
        format="json",
    )
    field_response = api_client.post(
        reverse("inventory:custom-field-list"),
        {
            "field_key": "connector_type",
            "label": "Connector Type",
            "field_type": "select",
            "scope": "category",
            "category": str(category.id),
            "options": [
                {"value": "banana", "label": "Banana"},
                {"value": "bnc", "label": "BNC"},
            ],
        },
        format="json",
    )

    assert location_response.status_code == 201
    assert location_response.json()["code"] == "CAB-01"
    assert field_response.status_code == 201, field_response.json()
    assert len(field_response.json()["options"]) == 2


@pytest.mark.django_db
def test_equipment_id_is_immutable(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    authenticate(api_client, user)

    response = api_client.patch(
        reverse("inventory:equipment-detail", args=(equipment.id,)),
        {"equipment_id": "PSU-REPLACED"},
        format="json",
    )

    assert response.status_code == 400
    assert "cannot be changed" in response.json()["equipment_id"][0]


@pytest.mark.django_db
def test_location_hierarchy_rejects_cycles(
    api_client: APIClient,
    user: User,
) -> None:
    authenticate(api_client, user)
    parent = Location.objects.create(code="LAB", name="Main Lab")
    child = Location.objects.create(code="CAB-01", name="Cabinet 01", parent=parent)

    response = api_client.patch(
        reverse("inventory:location-detail", args=(parent.id,)),
        {"parent": str(child.id)},
        format="json",
    )

    assert response.status_code == 400
    assert "cannot contain a cycle" in response.json()["parent"][0]


@pytest.mark.django_db
def test_checked_out_status_requires_custody_workflow(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)

    response = api_client.post(
        reverse("inventory:equipment-list"),
        {
            "equipment_id": "PSU-MANUAL-OUT",
            "name": "Invalid Manual Checkout",
            "category": str(category.id),
            "status": "checked_out",
        },
        format="json",
    )

    assert response.status_code == 400
    assert "checkout workflow" in response.json()["status"][0]
