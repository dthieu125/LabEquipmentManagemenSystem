import io
from collections.abc import Iterable
from typing import Any, cast

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import StreamingHttpResponse
from django.urls import reverse
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.data_exchange.models import ExportJob, ImportJob, JobStatus
from apps.inventory.models import (
    CustomFieldDefinition,
    Equipment,
    EquipmentCategory,
    EquipmentCustomValue,
    Location,
)


def authenticate(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)


def upload_csv(
    api_client: APIClient,
    content: str,
    filename: str = "equipment.csv",
) -> Any:
    uploaded = SimpleUploadedFile(filename, content.encode(), content_type="text/csv")
    return api_client.post(reverse("data_exchange:import-job-preview"), {"file": uploaded})


def confirm_import(
    api_client: APIClient,
    job_id: str,
    mapping: dict[str, str],
    mode: str = "upsert",
) -> Any:
    return api_client.post(
        reverse("data_exchange:import-job-confirm", args=(job_id,)),
        {"mode": mode, "column_mapping": mapping},
        format="json",
    )


@pytest.mark.django_db
def test_import_endpoints_require_authentication(api_client: APIClient) -> None:
    assert api_client.get(reverse("data_exchange:import-job-list")).status_code == 401
    assert api_client.get(reverse("data_exchange:export-job-list")).status_code == 401


@pytest.mark.django_db
def test_csv_preview_and_confirm_import_typed_custom_values(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
    location: Location,
    custom_field: CustomFieldDefinition,
) -> None:
    authenticate(api_client, user)
    content = (
        "Equipment ID,Name,Category,Location,Part Number\n"
        f"PSU-IMPORT-1,Imported Power Supply,{category.code},{location.code},PN-100\n"
        f"PSU-IMPORT-2,Second Power Supply,{category.name},{location.name},PN-200\n"
    )

    preview = upload_csv(api_client, content)

    assert preview.status_code == 201, preview.json()
    assert preview.json()["status"] == JobStatus.PREVIEW_READY
    assert preview.json()["summary"]["total_rows"] == 2
    assert preview.json()["suggested_mapping"]["Equipment ID"] == "equipment_id"
    assert preview.json()["suggested_mapping"]["Part Number"] == "custom.part_number"

    confirmed = confirm_import(
        api_client,
        preview.json()["id"],
        {
            "Equipment ID": "equipment_id",
            "Name": "name",
            "Category": "category",
            "Location": "location",
            "Part Number": "custom.part_number",
        },
    )

    assert confirmed.status_code == 200, confirmed.json()
    assert confirmed.json()["status"] == JobStatus.COMPLETED
    assert confirmed.json()["summary"] == {
        "total_rows": 2,
        "created": 2,
        "updated": 0,
        "skipped": 0,
        "failed": 0,
    }
    imported = Equipment.objects.get(equipment_id="PSU-IMPORT-1")
    assert imported.current_location == location
    custom_value = EquipmentCustomValue.objects.get(
        equipment=imported,
        field_definition=custom_field,
    )
    assert custom_value.text_value == "PN-100"


@pytest.mark.django_db
def test_import_error_report_and_duplicate_row_detection(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
    custom_field: CustomFieldDefinition,
) -> None:
    authenticate(api_client, user)
    content = (
        "Equipment ID,Name,Category,Part Number\n"
        f"DUP-IMPORT-1,Valid Device,{category.code},PN-1\n"
        f"DUP-IMPORT-1,Duplicate Device,{category.code},PN-2\n"
        "BAD-CATEGORY,Unknown Category,DOES-NOT-EXIST,PN-3\n"
    )
    preview = upload_csv(api_client, content)
    confirmed = confirm_import(
        api_client,
        preview.json()["id"],
        {
            "Equipment ID": "equipment_id",
            "Name": "name",
            "Category": "category",
            "Part Number": "custom.part_number",
        },
    )

    assert confirmed.json()["status"] == JobStatus.COMPLETED
    assert confirmed.json()["summary"]["created"] == 1
    assert confirmed.json()["summary"]["failed"] == 2
    assert confirmed.json()["has_error_report"] is True
    report = cast(
        StreamingHttpResponse,
        api_client.get(
            reverse("data_exchange:import-job-error-report", args=(preview.json()["id"],))
        ),
    )
    report_content = b"".join(cast(Iterable[bytes], report.streaming_content)).decode("utf-8-sig")
    assert report.status_code == 200
    assert "occurs more than once" in report_content
    assert "Unknown active category" in report_content


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mode", "expected_created", "expected_updated", "expected_skipped", "expected_failed"),
    [
        ("create_only", 0, 0, 0, 1),
        ("update_only", 0, 1, 0, 0),
        ("upsert", 0, 1, 0, 0),
        ("skip_duplicates", 0, 0, 1, 0),
    ],
)
def test_import_duplicate_modes(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
    category: EquipmentCategory,
    custom_field: CustomFieldDefinition,
    mode: str,
    expected_created: int,
    expected_updated: int,
    expected_skipped: int,
    expected_failed: int,
) -> None:
    authenticate(api_client, user)
    content = (
        "Equipment ID,Name,Category,Part Number\n"
        f"{equipment.equipment_id},Updated Device,{category.code},PN-UPDATED\n"
    )
    preview = upload_csv(api_client, content, filename=f"{mode}.csv")
    confirmed = confirm_import(
        api_client,
        preview.json()["id"],
        {
            "Equipment ID": "equipment_id",
            "Name": "name",
            "Category": "category",
            "Part Number": "custom.part_number",
        },
        mode,
    )

    summary = confirmed.json()["summary"]
    assert summary["created"] == expected_created
    assert summary["updated"] == expected_updated
    assert summary["skipped"] == expected_skipped
    assert summary["failed"] == expected_failed


@pytest.mark.django_db
def test_import_auto_creates_missing_custom_fields(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    content = (
        "Equipment ID,Name,Category,Inventory Tag,Acquisition Cost\n"
        f"NEW-FIELD-1,Imported Device,{category.code},INV-2026-0001,12500000\n"
    )

    preview = upload_csv(api_client, content)
    confirmed = confirm_import(
        api_client,
        preview.json()["id"],
        {
            "Equipment ID": "equipment_id",
            "Name": "name",
            "Category": "category",
            "Inventory Tag": "custom.inventory_tag",
            "Acquisition Cost": "custom.acquisition_cost",
        },
    )

    assert confirmed.status_code == 200, confirmed.json()
    assert confirmed.json()["status"] == JobStatus.COMPLETED
    assert confirmed.json()["summary"]["created"] == 1

    tag_field = CustomFieldDefinition.objects.get(field_key="inventory_tag")
    cost_field = CustomFieldDefinition.objects.get(field_key="acquisition_cost")
    assert tag_field.is_active is True
    assert tag_field.scope == "global"

    imported = Equipment.objects.get(equipment_id="NEW-FIELD-1")
    assert (
        EquipmentCustomValue.objects.get(
            equipment=imported,
            field_definition=tag_field,
        ).text_value
        == "INV-2026-0001"
    )
    assert (
        EquipmentCustomValue.objects.get(
            equipment=imported,
            field_definition=cost_field,
        ).text_value
        == "12500000"
    )


@pytest.mark.django_db
def test_import_rejects_invalid_new_custom_field_key(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    content = f"Equipment ID,Name,Category,Odd Column\nBAD-KEY-1,Device,{category.code},Value\n"
    preview = upload_csv(api_client, content)

    invalid = confirm_import(
        api_client,
        preview.json()["id"],
        {
            "Equipment ID": "equipment_id",
            "Name": "name",
            "Category": "category",
            "Odd Column": "custom.not a valid key",
        },
    )

    assert invalid.status_code == 400
    assert "Unknown target fields" in invalid.json()["column_mapping"][0]


@pytest.mark.django_db
def test_xlsx_preview_and_invalid_mapping(
    api_client: APIClient,
    user: User,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Equipment ID", "Name", "Category"])
    worksheet.append(["XLSX-1", "Workbook Device", category.code])
    output = io.BytesIO()
    workbook.save(output)
    uploaded = SimpleUploadedFile(
        "equipment.xlsx",
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    preview = api_client.post(reverse("data_exchange:import-job-preview"), {"file": uploaded})
    invalid = confirm_import(
        api_client,
        preview.json()["id"],
        {"Equipment ID": "name", "Name": "name", "Category": "category"},
    )

    assert preview.json()["file_format"] == "xlsx"
    assert preview.json()["preview_rows"][0]["Equipment ID"] == "XLSX-1"
    assert invalid.status_code == 400
    assert "mapped more than once" in invalid.json()["column_mapping"][0]


@pytest.mark.django_db
def test_malformed_upload_becomes_failed_job(api_client: APIClient, user: User) -> None:
    authenticate(api_client, user)

    response = upload_csv(api_client, "", filename="empty.csv")
    wrong_extension = SimpleUploadedFile("equipment.txt", b"value", content_type="text/plain")
    wrong_response = api_client.post(
        reverse("data_exchange:import-job-preview"),
        {"file": wrong_extension},
    )

    assert response.status_code == 400
    assert wrong_response.status_code == 400


@pytest.mark.django_db
def test_csv_export_respects_filter_and_selected_fields(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
    category: EquipmentCategory,
) -> None:
    authenticate(api_client, user)
    Equipment.objects.create(
        equipment_id="OTHER-1",
        name="Other category device",
        category=EquipmentCategory.objects.create(code="OTHER", name="Other"),
    )

    response = api_client.post(
        reverse("data_exchange:export-job-list"),
        {
            "file_format": "csv",
            "selected_fields": ["equipment_id", "name", "category"],
            "filters": {"category": str(category.id)},
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    assert response.json()["status"] == JobStatus.COMPLETED
    assert response.json()["row_count"] == 1
    download = cast(
        StreamingHttpResponse,
        api_client.get(reverse("data_exchange:export-job-download", args=(response.json()["id"],))),
    )
    content = b"".join(cast(Iterable[bytes], download.streaming_content)).decode("utf-8-sig")
    assert download.status_code == 200
    assert "Equipment ID,Name,Category" in content
    assert equipment.equipment_id in content
    assert "OTHER-1" not in content


@pytest.mark.django_db
def test_xlsx_export_is_downloadable(
    api_client: APIClient,
    user: User,
    equipment: Equipment,
) -> None:
    authenticate(api_client, user)

    response = api_client.post(
        reverse("data_exchange:export-job-list"),
        {"file_format": "xlsx", "selected_fields": ["equipment_id", "name"], "filters": {}},
        format="json",
    )
    download = cast(
        StreamingHttpResponse,
        api_client.get(reverse("data_exchange:export-job-download", args=(response.json()["id"],))),
    )
    content = b"".join(cast(Iterable[bytes], download.streaming_content))
    workbook = load_workbook(io.BytesIO(content), read_only=True)
    values = list(workbook.active.iter_rows(values_only=True))
    workbook.close()

    assert response.json()["status"] == JobStatus.COMPLETED
    assert values[0] == ("Equipment ID", "Name")
    assert values[1][0] == equipment.equipment_id
    assert ExportJob.objects.get(pk=response.json()["id"]).result_file
    assert ImportJob.objects.count() == 0
