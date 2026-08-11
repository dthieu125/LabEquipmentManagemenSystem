from typing import Any, ClassVar, cast

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.accounts.models import User
from apps.accounts.permissions import HasBusinessPermission
from apps.common.pagination import ConfigurablePageNumberPagination
from apps.common.services import record_audit
from apps.inventory.models import (
    CustomFieldDefinition,
    Equipment,
    EquipmentCategory,
    EquipmentStatus,
    Location,
)
from apps.inventory.serializers import (
    CustomFieldDefinitionSerializer,
    EquipmentCategorySerializer,
    EquipmentSerializer,
    LocationSerializer,
)


class EquipmentCategoryViewSet(viewsets.ModelViewSet[EquipmentCategory]):
    serializer_class = EquipmentCategorySerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "equipment.view",
        "retrieve": "equipment.view",
        "create": "equipment.category_manage",
        "update": "equipment.category_manage",
        "partial_update": "equipment.category_manage",
        "destroy": "equipment.category_manage",
    }
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("code", "name", "description")
    ordering_fields = ("code", "name", "created_at")

    def get_queryset(self) -> QuerySet[EquipmentCategory]:
        return EquipmentCategory.objects.annotate(equipment_count=Count("equipment", distinct=True))


class LocationViewSet(viewsets.ModelViewSet[Location]):
    serializer_class = LocationSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "equipment.view",
        "retrieve": "equipment.view",
        "create": "equipment.location_manage",
        "update": "equipment.location_manage",
        "partial_update": "equipment.location_manage",
        "destroy": "equipment.location_manage",
    }
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("code", "name", "description")
    ordering_fields = ("code", "name", "created_at")

    def get_queryset(self) -> QuerySet[Location]:
        return Location.objects.select_related("parent").annotate(
            equipment_count=Count("equipment", distinct=True)
        )


class CustomFieldDefinitionViewSet(viewsets.ModelViewSet[CustomFieldDefinition]):
    serializer_class = CustomFieldDefinitionSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "equipment.view",
        "retrieve": "equipment.view",
        "create": "equipment.custom_field_manage",
        "update": "equipment.custom_field_manage",
        "partial_update": "equipment.custom_field_manage",
        "destroy": "equipment.custom_field_manage",
    }
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("field_key", "label", "description")
    ordering_fields = ("display_order", "label", "created_at")

    def get_queryset(self) -> QuerySet[CustomFieldDefinition]:
        queryset = CustomFieldDefinition.objects.select_related("category").prefetch_related(
            "options"
        )
        category_id = self.request.query_params.get("category")
        if category_id:
            queryset = queryset.filter(
                Q(scope="global")
                | Q(category_id=category_id)
                | Q(scope="ad_hoc", category__isnull=True)
            )
        active = self.request.query_params.get("active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return queryset


class EquipmentViewSet(viewsets.ModelViewSet[Equipment]):
    serializer_class = EquipmentSerializer
    pagination_class = ConfigurablePageNumberPagination
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "equipment.view",
        "retrieve": "equipment.view",
        "statistics": "equipment.view",
        "create": "equipment.create",
        "update": "equipment.edit",
        "partial_update": "equipment.edit",
        "destroy": "equipment.archive",
        "restore": "equipment.archive",
    }
    filterset_fields: ClassVar[dict[str, tuple[str, ...]]] = {
        "category": ("exact",),
        "status": ("exact", "in"),
        "current_location": ("exact",),
        "owner": ("exact",),
    }
    search_fields = (
        "equipment_id",
        "name",
        "manufacturer",
        "model",
        "serial_number",
        "description",
    )
    ordering_fields = (
        "equipment_id",
        "name",
        "status",
        "created_at",
        "updated_at",
    )
    ordering = ("equipment_id",)

    def get_queryset(self) -> QuerySet[Equipment]:
        queryset = (
            Equipment.objects.select_related(
                "category",
                "current_location",
                "owner",
            )
            .prefetch_related("custom_values__field_definition")
            .all()
        )
        include_archived = self.request.query_params.get("include_archived") == "true"
        if not include_archived:
            queryset = queryset.filter(archived_at__isnull=True)
        return queryset

    def perform_create(self, serializer: BaseSerializer[Equipment]) -> None:
        actor = cast(User, self.request.user)
        with transaction.atomic():
            equipment = serializer.save(
                created_by=actor,
                updated_by=actor,
            )
            record_audit(
                actor=actor,
                action="equipment.created",
                entity_type="equipment",
                entity_id=equipment.id,
                changes={"equipment_id": equipment.equipment_id},
            )

    def perform_update(self, serializer: BaseSerializer[Equipment]) -> None:
        actor = cast(User, self.request.user)
        with transaction.atomic():
            equipment = serializer.save(updated_by=actor)
            record_audit(
                actor=actor,
                action="equipment.updated",
                entity_type="equipment",
                entity_id=equipment.id,
                changes={"version": equipment.version},
            )

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        equipment = self.get_object()
        if equipment.archived_at is not None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        actor = cast(User, request.user)
        with transaction.atomic():
            equipment.archived_at = timezone.now()
            equipment.archived_by = actor
            equipment.updated_by = actor
            equipment.status = EquipmentStatus.ARCHIVED
            equipment.save()
            record_audit(
                actor=actor,
                action="equipment.archived",
                entity_type="equipment",
                entity_id=equipment.id,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=("post",))
    def restore(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        lookup_url_kwarg = self.lookup_url_kwarg or self.lookup_field
        equipment = get_object_or_404(
            Equipment.objects.select_related(
                "category",
                "current_location",
                "owner",
            ).prefetch_related("custom_values__field_definition"),
            **{self.lookup_field: kwargs[lookup_url_kwarg]},
        )
        self.check_object_permissions(request, equipment)
        actor = cast(User, request.user)
        with transaction.atomic():
            equipment.archived_at = None
            equipment.archived_by = None
            equipment.updated_by = actor
            equipment.status = EquipmentStatus.AVAILABLE
            equipment.save()
            record_audit(
                actor=actor,
                action="equipment.restored",
                entity_type="equipment",
                entity_id=equipment.id,
            )
        return Response(self.get_serializer(equipment).data)

    @action(detail=False, methods=("get",))
    def statistics(self, request: Request) -> Response:
        queryset = self.get_queryset()
        status_counts = {
            item["status"]: item["count"]
            for item in queryset.values("status").annotate(count=Count("id"))
        }
        return Response(
            {
                "total": queryset.count(),
                "by_status": status_counts,
                "categories": queryset.values("category").distinct().count(),
            }
        )
