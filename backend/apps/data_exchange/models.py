from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel, UUIDModel


class ExchangeFileFormat(models.TextChoices):
    CSV = "csv", "CSV"
    XLSX = "xlsx", "Excel workbook"


class JobStatus(models.TextChoices):
    VALIDATING = "validating", "Validating"
    PREVIEW_READY = "preview_ready", "Preview ready"
    QUEUED = "queued", "Queued"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class ImportMode(models.TextChoices):
    CREATE_ONLY = "create_only", "Create only"
    UPDATE_ONLY = "update_only", "Update only"
    UPSERT = "upsert", "Create or update"
    SKIP_DUPLICATES = "skip_duplicates", "Create and skip duplicates"


class ImportJob(UUIDModel, TimeStampedModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="equipment_import_jobs",
    )
    source_file = models.FileField(upload_to="data_exchange/imports/%Y/%m/%d/")
    original_filename = models.CharField(max_length=255)
    file_format = models.CharField(max_length=10, choices=ExchangeFileFormat.choices)
    status = models.CharField(
        max_length=30,
        choices=JobStatus.choices,
        default=JobStatus.VALIDATING,
        db_index=True,
    )
    mode = models.CharField(
        max_length=30,
        choices=ImportMode.choices,
        default=ImportMode.UPSERT,
    )
    source_columns = models.JSONField(default=list, blank=True)
    suggested_mapping = models.JSONField(default=dict, blank=True)
    column_mapping = models.JSONField(default=dict, blank=True)
    preview_rows = models.JSONField(default=list, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    error_report = models.FileField(
        upload_to="data_exchange/import-errors/%Y/%m/%d/",
        blank=True,
    )
    error_message = models.TextField(blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("created_by", "-created_at")),
            models.Index(fields=("status", "-created_at")),
        ]

    def __str__(self) -> str:
        return f"Import {self.original_filename} ({self.get_status_display()})"


class ExportJob(UUIDModel, TimeStampedModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="equipment_export_jobs",
    )
    file_format = models.CharField(max_length=10, choices=ExchangeFileFormat.choices)
    status = models.CharField(
        max_length=30,
        choices=JobStatus.choices,
        default=JobStatus.QUEUED,
        db_index=True,
    )
    filters = models.JSONField(default=dict, blank=True)
    selected_fields = models.JSONField(default=list, blank=True)
    result_file = models.FileField(
        upload_to="data_exchange/exports/%Y/%m/%d/",
        blank=True,
    )
    row_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("created_by", "-created_at")),
            models.Index(fields=("status", "-created_at")),
        ]

    def __str__(self) -> str:
        return f"{self.get_file_format_display()} export ({self.get_status_display()})"
