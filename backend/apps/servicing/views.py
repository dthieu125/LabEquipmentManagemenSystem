from datetime import timedelta
from typing import Any, ClassVar, cast

from django.db.models import Count, QuerySet
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import HasBusinessPermission
from apps.common.services import record_audit
from apps.servicing.models import CalibrationRecord, MaintenanceRecord, ServiceStatus
from apps.servicing.serializers import (
    CalibrationRecordSerializer,
    CompleteCalibrationSerializer,
    CompleteMaintenanceSerializer,
    MaintenanceRecordSerializer,
)
from apps.servicing.services import (
    cancel_service_record,
    complete_calibration,
    complete_maintenance,
    start_calibration,
    start_maintenance,
)


class CalibrationRecordViewSet(viewsets.ModelViewSet[CalibrationRecord]):
    serializer_class = CalibrationRecordSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "servicing.calibration_view",
        "retrieve": "servicing.calibration_view",
        "statistics": "servicing.calibration_view",
        "create": "servicing.calibration_manage",
        "start": "servicing.calibration_manage",
        "complete": "servicing.calibration_manage",
        "cancel": "servicing.calibration_manage",
    }
    http_method_names = ("get", "post", "head", "options")
    filterset_fields: ClassVar[dict[str, tuple[str, ...]]] = {
        "equipment": ("exact",),
        "status": ("exact", "in"),
        "scheduled_date": ("exact", "gte", "lte"),
        "next_due_date": ("exact", "gte", "lte"),
        "result": ("exact",),
    }
    search_fields = (
        "equipment__equipment_id",
        "equipment__name",
        "provider",
        "certificate_number",
    )
    ordering_fields = ("scheduled_date", "next_due_date", "performed_at", "created_at")
    ordering = ("scheduled_date",)

    def get_queryset(self) -> QuerySet[CalibrationRecord]:
        queryset = CalibrationRecord.objects.select_related(
            "equipment", "created_by", "completed_by"
        )
        if self.request.query_params.get("overdue") == "true":
            queryset = queryset.filter(
                status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
                scheduled_date__lt=timezone.localdate(),
            )
        return queryset

    def perform_create(self, serializer: Any) -> None:
        actor = cast(User, self.request.user)
        record = serializer.save(created_by=actor)
        record_audit(
            actor=actor,
            action="servicing.calibration_scheduled",
            entity_type="equipment",
            entity_id=record.equipment_id,
            changes={
                "calibration_record": str(record.id),
                "scheduled_date": str(record.scheduled_date),
            },
        )

    @action(detail=True, methods=("post",))
    def start(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        record = start_calibration(record=self.get_object(), actor=cast(User, request.user))
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=True, methods=("post",))
    def complete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        input_serializer = CompleteCalibrationSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        record = complete_calibration(
            record=self.get_object(),
            actor=cast(User, request.user),
            **input_serializer.validated_data,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=True, methods=("post",))
    def cancel(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        record = cancel_service_record(record=self.get_object(), actor=cast(User, request.user))
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=False, methods=("get",))
    def statistics(self, request: Request) -> Response:
        queryset = self.get_queryset()
        by_status = {
            item["status"]: item["count"]
            for item in queryset.values("status").annotate(count=Count("id"))
        }
        today = timezone.localdate()
        return Response(
            {
                "total": queryset.count(),
                "by_status": by_status,
                "overdue": queryset.filter(
                    status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
                    scheduled_date__lt=today,
                ).count(),
                "due_within_30_days": queryset.filter(
                    status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
                    scheduled_date__range=(today, today + timedelta(days=30)),
                ).count(),
            }
        )


class MaintenanceRecordViewSet(viewsets.ModelViewSet[MaintenanceRecord]):
    serializer_class = MaintenanceRecordSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "servicing.maintenance_view",
        "retrieve": "servicing.maintenance_view",
        "statistics": "servicing.maintenance_view",
        "create": "servicing.maintenance_manage",
        "start": "servicing.maintenance_manage",
        "complete": "servicing.maintenance_manage",
        "cancel": "servicing.maintenance_manage",
    }
    http_method_names = ("get", "post", "head", "options")
    filterset_fields: ClassVar[dict[str, tuple[str, ...]]] = {
        "equipment": ("exact",),
        "maintenance_type": ("exact",),
        "status": ("exact", "in"),
        "scheduled_date": ("exact", "gte", "lte"),
        "technician": ("exact",),
    }
    search_fields = (
        "equipment__equipment_id",
        "equipment__name",
        "title",
        "description",
        "vendor",
        "technician__email",
    )
    ordering_fields = ("scheduled_date", "started_at", "completed_at", "created_at")
    ordering = ("scheduled_date",)

    def get_queryset(self) -> QuerySet[MaintenanceRecord]:
        queryset = MaintenanceRecord.objects.select_related(
            "equipment", "technician", "created_by", "completed_by"
        )
        if self.request.query_params.get("overdue") == "true":
            queryset = queryset.filter(
                status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
                scheduled_date__lt=timezone.localdate(),
            )
        return queryset

    def perform_create(self, serializer: Any) -> None:
        actor = cast(User, self.request.user)
        record = serializer.save(created_by=actor)
        record_audit(
            actor=actor,
            action="servicing.maintenance_scheduled",
            entity_type="equipment",
            entity_id=record.equipment_id,
            changes={
                "maintenance_record": str(record.id),
                "scheduled_date": str(record.scheduled_date),
            },
        )

    @action(detail=True, methods=("post",))
    def start(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        record = start_maintenance(record=self.get_object(), actor=cast(User, request.user))
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=True, methods=("post",))
    def complete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        input_serializer = CompleteMaintenanceSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        record = complete_maintenance(
            record=self.get_object(),
            actor=cast(User, request.user),
            **input_serializer.validated_data,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=True, methods=("post",))
    def cancel(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        record = cancel_service_record(record=self.get_object(), actor=cast(User, request.user))
        return Response(self.get_serializer(self.get_queryset().get(pk=record.pk)).data)

    @action(detail=False, methods=("get",))
    def statistics(self, request: Request) -> Response:
        queryset = self.get_queryset()
        by_status = {
            item["status"]: item["count"]
            for item in queryset.values("status").annotate(count=Count("id"))
        }
        today = timezone.localdate()
        return Response(
            {
                "total": queryset.count(),
                "by_status": by_status,
                "overdue": queryset.filter(
                    status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
                    scheduled_date__lt=today,
                ).count(),
                "scheduled_today": queryset.filter(
                    status=ServiceStatus.SCHEDULED,
                    scheduled_date=today,
                ).count(),
            }
        )
