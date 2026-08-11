import csv
import io
import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework import serializers

from apps.accounts.models import User
from apps.common.services import record_audit
from apps.data_exchange.models import ExportJob, ImportJob, ImportMode, JobStatus
from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldScope,
    CustomFieldType,
    Equipment,
    EquipmentCategory,
    EquipmentStatus,
    Location,
)
from apps.inventory.serializers import EquipmentSerializer
from apps.notifications.models import NotificationLevel
from apps.notifications.services import create_notification

IGNORE_FIELD = "__ignore__"

CUSTOM_FIELD_KEY_PATTERN = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")


def _custom_field_key(target: str) -> str | None:
    if not target.startswith("custom."):
        return None
    key = target.removeprefix("custom.")
    return key if CUSTOM_FIELD_KEY_PATTERN.fullmatch(key) else None


CORE_IMPORT_FIELDS: dict[str, str] = {
    "equipment_id": "Equipment ID",
    "name": "Name",
    "category": "Category code or name",
    "manufacturer": "Manufacturer",
    "model": "Model",
    "serial_number": "Serial Number",
    "status": "Status",
    "location": "Location code or name",
    "description": "Description",
    "condition_notes": "Condition Notes",
}

CORE_EXPORT_FIELDS: dict[str, str] = {
    "equipment_id": "Equipment ID",
    "name": "Name",
    "category": "Category",
    "manufacturer": "Manufacturer",
    "model": "Model",
    "serial_number": "Serial Number",
    "status": "Status",
    "location": "Location",
    "current_external_location": "External Location",
    "owner_email": "Owner Email",
    "description": "Description",
    "condition_notes": "Condition Notes",
    "created_at": "Created At",
    "updated_at": "Updated At",
}

DEFAULT_EXPORT_FIELDS = [
    "equipment_id",
    "name",
    "category",
    "manufacturer",
    "model",
    "serial_number",
    "status",
    "location",
    "owner_email",
]

HEADER_ALIASES: dict[str, str] = {
    "equipmentid": "equipment_id",
    "deviceid": "equipment_id",
    "assetid": "equipment_id",
    "name": "name",
    "equipmentname": "name",
    "devicename": "name",
    "category": "category",
    "categorycode": "category",
    "categoryname": "category",
    "manufacturer": "manufacturer",
    "maker": "manufacturer",
    "model": "model",
    "serial": "serial_number",
    "serialnumber": "serial_number",
    "status": "status",
    "location": "location",
    "locationcode": "location",
    "locationname": "location",
    "currentlocation": "location",
    "owner": "owner_email",
    "owneremail": "owner_email",
    "custodian": "owner_email",
    "custodianemail": "owner_email",
    "description": "description",
    "condition": "condition_notes",
    "conditionnotes": "condition_notes",
}


class DataExchangeError(ValueError):
    pass


def _normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _serializable_cell(value: Any) -> Any:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _validated_headers(raw_headers: Iterable[Any]) -> list[str]:
    headers = [str(value).strip() if value is not None else "" for value in raw_headers]
    if not headers or not any(headers):
        raise DataExchangeError("The file does not contain a header row.")
    if len(headers) > 200:
        raise DataExchangeError("Import files may contain at most 200 columns.")
    if any(not header for header in headers):
        raise DataExchangeError("Every import column must have a non-empty header.")
    normalized = [_normalize_header(header) for header in headers]
    duplicates = sorted(
        {headers[index] for index, item in enumerate(normalized) if normalized.count(item) > 1}
    )
    if duplicates:
        raise DataExchangeError(f"Duplicate column headers: {', '.join(duplicates)}.")
    return headers


def _rows_from_values(headers: list[str], values: Iterable[Iterable[Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    maximum_rows = settings.DATA_EXCHANGE_MAX_IMPORT_ROWS
    for raw_row in values:
        cells = list(raw_row)
        if not any(value not in (None, "") for value in cells):
            continue
        if len(rows) >= maximum_rows:
            raise DataExchangeError(f"Import files may contain at most {maximum_rows} data rows.")
        rows.append(
            {
                header: _serializable_cell(cells[index] if index < len(cells) else None)
                for index, header in enumerate(headers)
            }
        )
    return rows


def parse_import_file(job: ImportJob) -> tuple[list[str], list[dict[str, Any]]]:
    job.source_file.open("rb")
    try:
        if job.file_format == "csv":
            raw_content = job.source_file.read()
            try:
                content = raw_content.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise DataExchangeError("CSV files must use UTF-8 encoding.") from exc
            sample = content[:8192]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            reader = csv.reader(io.StringIO(content), dialect)
            try:
                headers = _validated_headers(next(reader))
            except StopIteration as exc:
                raise DataExchangeError("The import file is empty.") from exc
            return headers, _rows_from_values(headers, reader)

        workbook = load_workbook(job.source_file, read_only=True, data_only=True)
        try:
            worksheet = workbook.active
            value_rows = worksheet.iter_rows(values_only=True)
            try:
                headers = _validated_headers(next(value_rows))
            except StopIteration as exc:
                raise DataExchangeError("The import workbook is empty.") from exc
            return headers, _rows_from_values(headers, value_rows)
        finally:
            workbook.close()
    finally:
        job.source_file.close()


def get_mapping_options() -> list[dict[str, str]]:
    options = [
        {"value": field_name, "label": label, "group": "Core fields"}
        for field_name, label in CORE_IMPORT_FIELDS.items()
    ]
    options.extend(
        {
            "value": f"custom.{definition.field_key}",
            "label": definition.label,
            "group": "Custom fields",
        }
        for definition in CustomFieldDefinition.objects.filter(is_active=True).order_by(
            "display_order", "label"
        )
    )
    options.append({"value": IGNORE_FIELD, "label": "Do not import", "group": "Other"})
    return options


def suggest_column_mapping(headers: list[str]) -> dict[str, str]:
    custom_aliases: dict[str, str] = {}
    for definition in CustomFieldDefinition.objects.filter(is_active=True):
        target = f"custom.{definition.field_key}"
        custom_aliases[_normalize_header(definition.field_key)] = target
        custom_aliases[_normalize_header(definition.label)] = target
    mapping: dict[str, str] = {}
    for header in headers:
        normalized = _normalize_header(header)
        mapping[header] = HEADER_ALIASES.get(
            normalized,
            custom_aliases.get(normalized, IGNORE_FIELD),
        )
    return mapping


def prepare_import_preview(job: ImportJob) -> None:
    headers, rows = parse_import_file(job)
    preview_count = settings.DATA_EXCHANGE_PREVIEW_ROWS
    job.source_columns = headers
    job.suggested_mapping = suggest_column_mapping(headers)
    job.preview_rows = rows[:preview_count]
    job.summary = {"total_rows": len(rows), "previewed_rows": min(len(rows), preview_count)}
    job.status = JobStatus.PREVIEW_READY
    job.error_message = ""
    job.save(
        update_fields=(
            "source_columns",
            "suggested_mapping",
            "preview_rows",
            "summary",
            "status",
            "error_message",
            "updated_at",
        )
    )


def validate_column_mapping(job: ImportJob, mapping: Mapping[str, Any]) -> dict[str, str]:
    allowed_targets = {option["value"] for option in get_mapping_options()}
    unknown_columns = set(mapping) - set(job.source_columns)
    if unknown_columns:
        raise serializers.ValidationError(
            {"column_mapping": f"Unknown source columns: {', '.join(sorted(unknown_columns))}."}
        )

    normalized_mapping = {
        source: str(mapping.get(source, IGNORE_FIELD)) for source in job.source_columns
    }
    invalid_targets = {
        target
        for target in set(normalized_mapping.values())
        if target not in allowed_targets and _custom_field_key(target) is None
    }
    if invalid_targets:
        raise serializers.ValidationError(
            {"column_mapping": f"Unknown target fields: {', '.join(sorted(invalid_targets))}."}
        )
    active_targets = [target for target in normalized_mapping.values() if target != IGNORE_FIELD]
    duplicate_targets = sorted(
        {target for target in active_targets if active_targets.count(target) > 1}
    )
    if duplicate_targets:
        raise serializers.ValidationError(
            {"column_mapping": f"Fields mapped more than once: {', '.join(duplicate_targets)}."}
        )
    if "equipment_id" not in active_targets:
        raise serializers.ValidationError(
            {"column_mapping": "Map one source column to Equipment ID."}
        )
    return normalized_mapping


def ensure_custom_field_definitions(mapping: Mapping[str, Any]) -> list[str]:
    """Create missing custom fields referenced by a column mapping and return their keys."""
    keys = {
        key for target in mapping.values() if (key := _custom_field_key(str(target))) is not None
    }
    if not keys:
        return []
    existing: dict[str, CustomFieldDefinition] = {
        item.field_key: item for item in CustomFieldDefinition.objects.filter(field_key__in=keys)
    }
    created: list[str] = []
    for key in sorted(keys):
        definition = existing.get(key)
        if definition is None:
            CustomFieldDefinition.objects.create(
                field_key=key,
                label=key.replace("_", " ").replace("-", " ").title(),
                field_type=CustomFieldType.TEXT,
                scope=CustomFieldScope.GLOBAL,
                required=False,
                is_reusable=True,
                is_active=True,
            )
            created.append(key)
        elif not definition.is_active:
            definition.is_active = True
            definition.save(update_fields=("is_active", "updated_at"))
            created.append(key)
    return created


def _lookup_category(raw_value: Any) -> EquipmentCategory:
    value = str(raw_value or "").strip()
    if not value:
        raise DataExchangeError("Category is required when creating equipment.")
    category = EquipmentCategory.objects.filter(code__iexact=value, is_active=True).first()
    if category is not None:
        return category
    matches = EquipmentCategory.objects.filter(name__iexact=value, is_active=True)
    if matches.count() > 1:
        raise DataExchangeError(f"Category name is ambiguous: {value}.")
    category = matches.first()
    if category is None:
        raise DataExchangeError(f"Unknown active category: {value}.")
    return category


def _lookup_location(raw_value: Any) -> Location | None:
    value = str(raw_value or "").strip()
    if not value:
        return None
    location = Location.objects.filter(code__iexact=value, is_active=True).first()
    if location is not None:
        return location
    matches = Location.objects.filter(name__iexact=value, is_active=True)
    if matches.count() > 1:
        raise DataExchangeError(f"Location name is ambiguous: {value}.")
    location = matches.first()
    if location is None:
        raise DataExchangeError(f"Unknown active location: {value}.")
    return location


def _normalize_status(raw_value: Any) -> str | None:
    value = str(raw_value or "").strip()
    if not value:
        return None
    normalized = re.sub(r"[\s-]+", "_", value.casefold())
    allowed = set(EquipmentStatus.values) - {
        EquipmentStatus.CHECKED_OUT,
        EquipmentStatus.ARCHIVED,
    }
    if normalized not in allowed:
        raise DataExchangeError(f"Unknown or custody-controlled status: {value}.")
    return normalized


def _custom_import_value(definition: CustomFieldDefinition, raw_value: Any) -> Any:
    if raw_value in (None, ""):
        return None
    if definition.field_type == CustomFieldType.MULTI_SELECT and isinstance(raw_value, str):
        return [item.strip() for item in raw_value.split(";") if item.strip()]
    return raw_value


def _row_payload(
    row: Mapping[str, Any],
    mapping: Mapping[str, str],
) -> tuple[str, dict[str, Any]]:
    payload: dict[str, Any] = {}
    custom_values: dict[str, Any] = {}
    custom_definitions = {
        item.field_key: item for item in CustomFieldDefinition.objects.filter(is_active=True)
    }
    for source, target in mapping.items():
        if target == IGNORE_FIELD:
            continue
        raw_value = row.get(source)
        if target.startswith("custom."):
            field_key = target.removeprefix("custom.")
            definition = custom_definitions[field_key]
            custom_values[field_key] = _custom_import_value(definition, raw_value)
        elif target == "category":
            payload["category"] = str(_lookup_category(raw_value).id)
        elif target == "location":
            location = _lookup_location(raw_value)
            payload["current_location"] = str(location.id) if location else None
        elif target == "status":
            status_value = _normalize_status(raw_value)
            if status_value is not None:
                payload["status"] = status_value
        elif target == "equipment_id":
            payload[target] = str(raw_value or "").strip().upper()
        else:
            payload[target] = str(raw_value or "").strip()
    if custom_values:
        payload["custom_fields"] = custom_values
    return str(payload.get("equipment_id", "")), payload


def _flatten_error_detail(detail: Any, prefix: str = "") -> list[str]:
    if isinstance(detail, Mapping):
        messages: list[str] = []
        for key, value in detail.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            messages.extend(_flatten_error_detail(value, child_prefix))
        return messages
    if isinstance(detail, list | tuple):
        return [message for item in detail for message in _flatten_error_detail(item, prefix)]
    return [f"{prefix}: {detail}" if prefix else str(detail)]


def _save_import_row(
    *,
    job: ImportJob,
    actor: User,
    equipment_id: str,
    payload: dict[str, Any],
) -> str:
    if not equipment_id:
        raise DataExchangeError("Equipment ID is required.")
    existing = Equipment.objects.filter(equipment_id__iexact=equipment_id).first()
    if existing is not None and existing.archived_at is not None:
        raise DataExchangeError("Archived equipment cannot be updated through import.")
    if job.mode == ImportMode.CREATE_ONLY and existing is not None:
        raise DataExchangeError("Equipment already exists in create-only mode.")
    if job.mode == ImportMode.UPDATE_ONLY and existing is None:
        raise DataExchangeError("Equipment does not exist in update-only mode.")
    if job.mode == ImportMode.SKIP_DUPLICATES and existing is not None:
        return "skipped"

    try:
        if existing is None:
            serializer = EquipmentSerializer(data=payload)
            serializer.is_valid(raise_exception=True)
            equipment = serializer.save(created_by=actor, updated_by=actor)
            action = "created"
        else:
            payload.pop("equipment_id", None)
            serializer = EquipmentSerializer(existing, data=payload, partial=True)
            serializer.is_valid(raise_exception=True)
            equipment = serializer.save(updated_by=actor)
            action = "updated"
    except serializers.ValidationError as exc:
        raise DataExchangeError("; ".join(_flatten_error_detail(exc.detail))) from exc

    record_audit(
        actor=actor,
        action=f"equipment.import_{action}",
        entity_type="equipment",
        entity_id=equipment.id,
        changes={"import_job": str(job.id)},
    )
    return action


def _save_error_report(job: ImportJob, errors: list[dict[str, Any]]) -> None:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=("row", "equipment_id", "errors"))
    writer.writeheader()
    writer.writerows(errors)
    filename = f"import-{job.id}-errors.csv"
    job.error_report.save(
        filename,
        ContentFile(("\ufeff" + output.getvalue()).encode()),
        save=False,
    )


def process_equipment_import(job: ImportJob) -> None:
    if job.created_by is None:
        raise DataExchangeError("The user who created this import no longer exists.")
    _, rows = parse_import_file(job)
    results = {"created": 0, "updated": 0, "skipped": 0, "failed": 0}
    errors: list[dict[str, Any]] = []
    seen_equipment_ids: set[str] = set()
    for row_number, row in enumerate(rows, start=2):
        equipment_id = ""
        try:
            equipment_id, payload = _row_payload(row, job.column_mapping)
            normalized_id = equipment_id.casefold()
            if normalized_id in seen_equipment_ids:
                raise DataExchangeError("Equipment ID occurs more than once in this file.")
            seen_equipment_ids.add(normalized_id)
            with transaction.atomic():
                outcome = _save_import_row(
                    job=job,
                    actor=job.created_by,
                    equipment_id=equipment_id,
                    payload=payload,
                )
            results[outcome] += 1
        except (DataExchangeError, KeyError) as exc:
            results["failed"] += 1
            errors.append(
                {
                    "row": row_number,
                    "equipment_id": equipment_id,
                    "errors": str(exc),
                }
            )

    if errors:
        _save_error_report(job, errors)
    job.summary = {"total_rows": len(rows), **results}
    job.status = JobStatus.COMPLETED
    job.completed_at = timezone.now()
    job.error_message = ""
    job.save(
        update_fields=(
            "summary",
            "status",
            "completed_at",
            "error_message",
            "error_report",
            "updated_at",
        )
    )
    record_audit(
        actor=job.created_by,
        action="data_exchange.import_completed",
        entity_type="import_job",
        entity_id=job.id,
        changes=job.summary,
    )
    create_notification(
        recipient=job.created_by,
        level=NotificationLevel.WARNING if results["failed"] else NotificationLevel.SUCCESS,
        title="Equipment import completed",
        message=(
            f"{results['created']} created, {results['updated']} updated, "
            f"{results['skipped']} skipped, and {results['failed']} failed."
        ),
        link="/import",
        source_type="import_job",
        source_id=job.id,
    )


def get_export_field_options() -> list[dict[str, str]]:
    options = [
        {"value": field_name, "label": label, "group": "Core fields"}
        for field_name, label in CORE_EXPORT_FIELDS.items()
    ]
    options.extend(
        {
            "value": f"custom.{definition.field_key}",
            "label": definition.label,
            "group": "Custom fields",
        }
        for definition in CustomFieldDefinition.objects.filter(is_active=True).order_by(
            "display_order", "label"
        )
    )
    return options


def validate_export_fields(fields: Iterable[Any]) -> list[str]:
    selected = [str(item) for item in fields]
    if not selected:
        return DEFAULT_EXPORT_FIELDS.copy()
    if len(selected) != len(set(selected)):
        raise serializers.ValidationError({"selected_fields": "Select each field only once."})
    allowed = {option["value"] for option in get_export_field_options()}
    invalid = set(selected) - allowed
    if invalid:
        raise serializers.ValidationError(
            {"selected_fields": f"Unknown export fields: {', '.join(sorted(invalid))}."}
        )
    return selected


def equipment_export_queryset(filters: Mapping[str, Any]) -> QuerySet[Equipment]:
    queryset = (
        Equipment.objects.select_related("category", "current_location", "owner")
        .prefetch_related("custom_values__field_definition")
        .all()
    )
    if not filters.get("include_archived", False):
        queryset = queryset.filter(archived_at__isnull=True)
    if filters.get("category"):
        queryset = queryset.filter(category_id=filters["category"])
    if filters.get("status"):
        queryset = queryset.filter(status=filters["status"])
    if filters.get("current_location"):
        queryset = queryset.filter(current_location_id=filters["current_location"])
    if filters.get("owner"):
        queryset = queryset.filter(owner_id=filters["owner"])
    search = str(filters.get("search", "")).strip()
    if search:
        queryset = queryset.filter(
            Q(equipment_id__icontains=search)
            | Q(name__icontains=search)
            | Q(manufacturer__icontains=search)
            | Q(model__icontains=search)
            | Q(serial_number__icontains=search)
            | Q(description__icontains=search)
        )
    return queryset.order_by("equipment_id")


def _export_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return ";".join(str(item) for item in value)
    return value


def _equipment_export_value(equipment: Equipment, field_name: str) -> Any:
    if field_name.startswith("custom."):
        field_key = field_name.removeprefix("custom.")
        custom_values = {
            item.field_definition.field_key: item.get_typed_value()
            for item in equipment.custom_values.all()
        }
        return _export_cell(custom_values.get(field_key))
    core_values: dict[str, Any] = {
        "equipment_id": equipment.equipment_id,
        "name": equipment.name,
        "category": equipment.category.code,
        "manufacturer": equipment.manufacturer,
        "model": equipment.model,
        "serial_number": equipment.serial_number,
        "status": equipment.status,
        "location": equipment.current_location.code if equipment.current_location else "",
        "current_external_location": equipment.current_external_location,
        "owner_email": equipment.owner.email if equipment.owner else "",
        "description": equipment.description,
        "condition_notes": equipment.condition_notes,
        "created_at": equipment.created_at,
        "updated_at": equipment.updated_at,
    }
    return _export_cell(core_values[field_name])


def _export_headers(selected_fields: list[str]) -> list[str]:
    custom_labels = {
        f"custom.{definition.field_key}": definition.label
        for definition in CustomFieldDefinition.objects.filter(is_active=True)
    }
    return [
        CORE_EXPORT_FIELDS[field_name]
        if field_name in CORE_EXPORT_FIELDS
        else custom_labels[field_name]
        for field_name in selected_fields
    ]


def _save_csv_export(job: ExportJob, rows: list[list[Any]], headers: list[str]) -> None:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    job.result_file.save(
        f"equipment-export-{job.id}.csv",
        ContentFile(("\ufeff" + output.getvalue()).encode()),
        save=False,
    )


def _save_xlsx_export(job: ExportJob, rows: list[list[Any]], headers: list[str]) -> None:
    workbook = Workbook(write_only=True)
    worksheet = workbook.create_sheet(title="Equipment")
    worksheet.append(headers)
    for row in rows:
        worksheet.append(row)
    output = io.BytesIO()
    workbook.save(output)
    job.result_file.save(
        f"equipment-export-{job.id}.xlsx",
        ContentFile(output.getvalue()),
        save=False,
    )


def process_equipment_export(job: ExportJob) -> None:
    if job.created_by is None:
        raise DataExchangeError("The user who created this export no longer exists.")
    equipment_records = list(equipment_export_queryset(job.filters))
    headers = _export_headers(job.selected_fields)
    rows = [
        [_equipment_export_value(equipment, field_name) for field_name in job.selected_fields]
        for equipment in equipment_records
    ]
    if job.file_format == "csv":
        _save_csv_export(job, rows, headers)
    else:
        _save_xlsx_export(job, rows, headers)
    job.row_count = len(rows)
    job.status = JobStatus.COMPLETED
    job.completed_at = timezone.now()
    job.error_message = ""
    job.save(
        update_fields=(
            "result_file",
            "row_count",
            "status",
            "completed_at",
            "error_message",
            "updated_at",
        )
    )
    record_audit(
        actor=job.created_by,
        action="data_exchange.export_completed",
        entity_type="export_job",
        entity_id=job.id,
        changes={"row_count": job.row_count, "file_format": job.file_format},
    )
    create_notification(
        recipient=job.created_by,
        level=NotificationLevel.SUCCESS,
        title="Equipment export ready",
        message=f"Your {job.file_format.upper()} export contains {job.row_count} rows.",
        link="/exports",
        source_type="export_job",
        source_id=job.id,
    )
