from pathlib import Path
from typing import Any

from django.conf import settings
from rest_framework import serializers

from apps.data_exchange.models import (
    ExchangeFileFormat,
    ExportJob,
    ImportJob,
    ImportMode,
)
from apps.data_exchange.services import validate_column_mapping, validate_export_fields
from apps.inventory.models import EquipmentStatus


class ImportJobSerializer(serializers.ModelSerializer[ImportJob]):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    has_error_report = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = (
            "id",
            "original_filename",
            "file_format",
            "status",
            "mode",
            "source_columns",
            "suggested_mapping",
            "column_mapping",
            "preview_rows",
            "summary",
            "error_message",
            "has_error_report",
            "created_by",
            "created_by_email",
            "confirmed_at",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_has_error_report(self, instance: ImportJob) -> bool:
        return bool(instance.error_report)


class ImportUploadSerializer(serializers.Serializer[Any]):
    file = serializers.FileField()

    def validate_file(self, value: Any) -> Any:
        extension = Path(value.name).suffix.casefold().lstrip(".")
        if extension not in ExchangeFileFormat.values:
            raise serializers.ValidationError("Upload a .csv or .xlsx file.")
        if value.size > settings.DATA_EXCHANGE_MAX_UPLOAD_SIZE:
            maximum_mb = settings.DATA_EXCHANGE_MAX_UPLOAD_SIZE // (1024 * 1024)
            raise serializers.ValidationError(f"Files may be at most {maximum_mb} MB.")
        if value.size == 0:
            raise serializers.ValidationError("The uploaded file is empty.")
        return value


class ImportConfirmSerializer(serializers.Serializer[Any]):
    mode = serializers.ChoiceField(choices=ImportMode.choices)
    column_mapping = serializers.DictField(child=serializers.CharField())

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        job = self.context["job"]
        attrs["column_mapping"] = validate_column_mapping(job, attrs["column_mapping"])
        return attrs


class ExportJobSerializer(serializers.ModelSerializer[ExportJob]):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    has_result_file = serializers.SerializerMethodField()

    class Meta:
        model = ExportJob
        fields = (
            "id",
            "file_format",
            "status",
            "filters",
            "selected_fields",
            "row_count",
            "error_message",
            "has_result_file",
            "created_by",
            "created_by_email",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_has_result_file(self, instance: ExportJob) -> bool:
        return bool(instance.result_file)


class ExportCreateSerializer(serializers.Serializer[Any]):
    file_format = serializers.ChoiceField(choices=ExchangeFileFormat.choices)
    selected_fields = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)

    def validate_selected_fields(self, value: list[Any]) -> list[str]:
        return validate_export_fields(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        attrs["selected_fields"] = validate_export_fields(attrs.get("selected_fields", []))
        return attrs

    def validate_filters(self, value: dict[str, Any]) -> dict[str, Any]:
        allowed_fields = {
            "search",
            "category",
            "status",
            "current_location",
            "current_custodian",
            "include_archived",
        }
        unknown = set(value) - allowed_fields
        if unknown:
            raise serializers.ValidationError(f"Unknown filters: {', '.join(sorted(unknown))}.")
        normalized: dict[str, Any] = {}
        if value.get("search"):
            normalized["search"] = serializers.CharField(max_length=200).run_validation(
                value["search"]
            )
        for field_name in ("category", "current_location", "current_custodian"):
            if value.get(field_name):
                normalized[field_name] = str(
                    serializers.UUIDField().run_validation(value[field_name])
                )
        if value.get("status"):
            normalized["status"] = serializers.ChoiceField(
                choices=EquipmentStatus.choices
            ).run_validation(value["status"])
        if "include_archived" in value:
            normalized["include_archived"] = serializers.BooleanField().run_validation(
                value["include_archived"]
            )
        return normalized
