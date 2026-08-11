from pathlib import Path
from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import HasBusinessPermission
from apps.data_exchange.models import ExportJob, ImportJob, JobStatus
from apps.data_exchange.serializers import (
    ExportCreateSerializer,
    ExportJobSerializer,
    ImportConfirmSerializer,
    ImportJobSerializer,
    ImportUploadSerializer,
)
from apps.data_exchange.services import (
    ensure_custom_field_definitions,
    get_export_field_options,
    get_mapping_options,
)
from apps.data_exchange.tasks import prepare_import_job, process_export_job, process_import_job


class OwnedJobQuerySetMixin:
    def owner_filter(self, request: Request) -> dict[str, Any]:
        user = cast(User, request.user)
        return {} if user.is_superuser else {"created_by": user}


class ImportJobViewSet(
    OwnedJobQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[ImportJob],
):
    serializer_class = ImportJobSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "data.import"
    ordering = ("-created_at",)
    queryset = ImportJob.objects.none()

    def get_queryset(self) -> QuerySet[ImportJob]:
        return ImportJob.objects.select_related("created_by").filter(
            **self.owner_filter(self.request)
        )

    @action(
        detail=False,
        methods=("post",),
        url_path="preview",
        parser_classes=(MultiPartParser, FormParser),
    )
    @extend_schema(request=ImportUploadSerializer, responses={201: ImportJobSerializer})
    def preview(self, request: Request) -> Response:
        request_serializer = ImportUploadSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        uploaded_file = request_serializer.validated_data["file"]
        actor = cast(User, request.user)
        job = ImportJob.objects.create(
            created_by=actor,
            source_file=uploaded_file,
            original_filename=Path(uploaded_file.name).name,
            file_format=Path(uploaded_file.name).suffix.casefold().lstrip("."),
        )
        prepare_import_job.delay(str(job.id))
        job.refresh_from_db()
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=("get",), url_path="mapping-options")
    @extend_schema(
        responses={
            200: inline_serializer(
                name="DataExchangeFieldOption",
                fields={
                    "value": serializers.CharField(),
                    "label": serializers.CharField(),
                    "group": serializers.CharField(),
                },
                many=True,
            )
        }
    )
    def mapping_options(self, request: Request) -> Response:
        return Response(get_mapping_options())

    @action(detail=True, methods=("post",))
    @extend_schema(request=ImportConfirmSerializer, responses={200: ImportJobSerializer})
    def confirm(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        job = self.get_object()
        request_serializer = ImportConfirmSerializer(
            data=request.data,
            context={**self.get_serializer_context(), "job": job},
        )
        request_serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            locked_job = ImportJob.objects.select_for_update().get(pk=job.pk)
            if locked_job.status != JobStatus.PREVIEW_READY:
                return Response(
                    {"detail": "Only a preview-ready import can be confirmed."},
                    status=status.HTTP_409_CONFLICT,
                )
            locked_job.mode = request_serializer.validated_data["mode"]
            locked_job.column_mapping = request_serializer.validated_data["column_mapping"]
            ensure_custom_field_definitions(locked_job.column_mapping)
            locked_job.status = JobStatus.QUEUED
            locked_job.confirmed_at = timezone.now()
            locked_job.error_message = ""
            locked_job.save(
                update_fields=(
                    "mode",
                    "column_mapping",
                    "status",
                    "confirmed_at",
                    "error_message",
                    "updated_at",
                )
            )
        process_import_job.delay(str(job.id))
        job.refresh_from_db()
        return Response(self.get_serializer(job).data)

    @action(detail=True, methods=("get",), url_path="error-report")
    @extend_schema(responses={(200, "text/csv"): OpenApiTypes.BINARY})
    def error_report(self, request: Request, *args: Any, **kwargs: Any) -> FileResponse | Response:
        job = self.get_object()
        if not job.error_report:
            return Response(
                {"detail": "This import does not have an error report."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return FileResponse(
            job.error_report.open("rb"),
            as_attachment=True,
            filename=Path(job.error_report.name).name,
        )


class ExportJobViewSet(
    OwnedJobQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[ExportJob],
):
    serializer_class = ExportJobSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "data.export"
    ordering = ("-created_at",)
    queryset = ExportJob.objects.none()

    def get_queryset(self) -> QuerySet[ExportJob]:
        return ExportJob.objects.select_related("created_by").filter(
            **self.owner_filter(self.request)
        )

    @extend_schema(request=ExportCreateSerializer, responses={201: ExportJobSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        request_serializer = ExportCreateSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        actor = cast(User, request.user)
        job = ExportJob.objects.create(created_by=actor, **request_serializer.validated_data)
        process_export_job.delay(str(job.id))
        job.refresh_from_db()
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=("get",), url_path="field-options")
    @extend_schema(
        responses={
            200: inline_serializer(
                name="DataExchangeExportFieldOption",
                fields={
                    "value": serializers.CharField(),
                    "label": serializers.CharField(),
                    "group": serializers.CharField(),
                },
                many=True,
            )
        }
    )
    def field_options(self, request: Request) -> Response:
        return Response(get_export_field_options())

    @action(detail=True, methods=("get",))
    @extend_schema(
        responses={
            (200, "text/csv"): OpenApiTypes.BINARY,
            (
                200,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ): OpenApiTypes.BINARY,
        }
    )
    def download(self, request: Request, *args: Any, **kwargs: Any) -> FileResponse | Response:
        job = self.get_object()
        if job.status != JobStatus.COMPLETED or not job.result_file:
            return Response(
                {"detail": "The export file is not ready."},
                status=status.HTTP_409_CONFLICT,
            )
        return FileResponse(
            job.result_file.open("rb"),
            as_attachment=True,
            filename=Path(job.result_file.name).name,
        )
