from typing import Any, ClassVar, cast

from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import HasBusinessPermission
from apps.custody.models import BorrowStatus, BorrowTransaction, EquipmentMovement
from apps.custody.serializers import (
    BorrowTransactionSerializer,
    CheckoutRequestSerializer,
    EquipmentMovementSerializer,
    ReturnRequestSerializer,
)
from apps.custody.services import checkout_equipment, return_equipment


class BorrowTransactionViewSet(viewsets.ModelViewSet[BorrowTransaction]):
    serializer_class = BorrowTransactionSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "custody.view",
        "retrieve": "custody.view",
        "statistics": "custody.view",
        "create": "custody.checkout",
        "return_items": "custody.return",
    }
    http_method_names = ("get", "post", "head", "options")
    filterset_fields: ClassVar[dict[str, tuple[str, ...]]] = {
        "status": ("exact", "in"),
        "borrower": ("exact",),
        "destination_type": ("exact",),
    }
    search_fields = (
        "transaction_number",
        "borrower__email",
        "borrower__display_name",
        "purpose",
        "external_destination",
        "items__equipment__equipment_id",
        "items__equipment__name",
    )
    ordering_fields = ("checked_out_at", "due_at", "updated_at", "transaction_number")
    ordering = ("-checked_out_at",)

    def get_queryset(self) -> QuerySet[BorrowTransaction]:
        queryset = (
            BorrowTransaction.objects.select_related(
                "borrower",
                "issued_by",
                "destination_location",
            )
            .prefetch_related(
                "items__equipment__category",
                "items__return_location",
                "items__received_by",
            )
            .all()
        )
        overdue = self.request.query_params.get("overdue")
        if overdue == "true":
            queryset = queryset.exclude(status=BorrowStatus.RETURNED).filter(
                due_at__lt=timezone.now()
            )
        return queryset.distinct()

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        request_serializer = CheckoutRequestSerializer(
            data=request.data,
            context=self.get_serializer_context(),
        )
        request_serializer.is_valid(raise_exception=True)
        actor = cast(User, request.user)
        borrow_transaction = checkout_equipment(
            actor=actor,
            **request_serializer.validated_data,
        )
        output = self.get_serializer(self.get_queryset().get(pk=borrow_transaction.pk))
        return Response(output.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",), url_path="return")
    def return_items(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        borrow_transaction = self.get_object()
        request_serializer = ReturnRequestSerializer(
            data=request.data,
            context=self.get_serializer_context(),
        )
        request_serializer.is_valid(raise_exception=True)
        actor = cast(User, request.user)
        returned_transaction = return_equipment(
            actor=actor,
            borrow_transaction=borrow_transaction,
            **request_serializer.validated_data,
        )
        output = self.get_serializer(self.get_queryset().get(pk=returned_transaction.pk))
        return Response(output.data)

    @action(detail=False, methods=("get",))
    def statistics(self, request: Request) -> Response:
        active_statuses = (BorrowStatus.OPEN, BorrowStatus.PARTIALLY_RETURNED)
        active_transactions = BorrowTransaction.objects.filter(status__in=active_statuses)
        return Response(
            {
                "active_transactions": active_transactions.count(),
                "checked_out_equipment": active_transactions.aggregate(
                    count=Count("items", filter=Q(items__returned_at__isnull=True))
                )["count"],
                "overdue_transactions": active_transactions.filter(
                    due_at__lt=timezone.now()
                ).count(),
                "active_borrowers": active_transactions.values("borrower").distinct().count(),
            }
        )


class EquipmentMovementViewSet(viewsets.ReadOnlyModelViewSet[EquipmentMovement]):
    serializer_class = EquipmentMovementSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "custody.view"
    filterset_fields: ClassVar[dict[str, tuple[str, ...]]] = {
        "equipment": ("exact",),
        "movement_type": ("exact",),
        "transaction": ("exact",),
    }
    search_fields = (
        "equipment__equipment_id",
        "equipment__name",
        "transaction__transaction_number",
    )
    ordering_fields = ("occurred_at",)
    ordering = ("-occurred_at",)

    def get_queryset(self) -> QuerySet[EquipmentMovement]:
        return EquipmentMovement.objects.select_related(
            "equipment",
            "transaction",
            "from_location",
            "to_location",
            "from_custodian",
            "to_custodian",
            "moved_by",
        )
