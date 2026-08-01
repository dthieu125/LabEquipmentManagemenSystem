from django.contrib import admin

from apps.data_exchange.models import ExportJob, ImportJob


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "status", "mode", "created_by", "created_at")
    list_filter = ("status", "mode", "file_format")
    search_fields = ("original_filename", "created_by__email")
    readonly_fields = ("source_columns", "preview_rows", "summary", "error_message")


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = ("id", "file_format", "status", "row_count", "created_by", "created_at")
    list_filter = ("status", "file_format")
    search_fields = ("created_by__email",)
    readonly_fields = ("filters", "selected_fields", "row_count", "error_message")
