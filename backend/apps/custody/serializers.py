from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User
from apps.custody.models import (
    BorrowTransaction,
    BorrowTransactionItem,
    DestinationType,
    EquipmentMovement,
    ReturnCondition,
)
from apps.inventory.models import Equipment, Location


class BorrowTransactionItemSerializer(serializers.ModelSerializer[BorrowTransactionItem]):
    equipment_id = serializers.CharField(source="equipment.equipment_id", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    category_name = serializers.CharField(source="equipment.category.name", read_only=True)
    return_location_name = serializers.CharField(source="return_location.name", read_only=True)
    is_returned = serializers.BooleanField(read_only=True)

    class Meta:
        model = BorrowTransactionItem
        fields = (
            "id",
            "equipment",
            "equipment_id",
            "equipment_name",
            "category_name",
            "checkout_condition",
            "returned_at",
            "return_location",
            "return_location_name",
            "return_condition",
            "return_notes",
            "received_by",
            "is_returned",
        )
        read_only_fields = fields


class BorrowTransactionSerializer(serializers.ModelSerializer[BorrowTransaction]):
    items = BorrowTransactionItemSerializer(many=True, read_only=True)
    borrower_name = serializers.CharField(source="borrower.display_name", read_only=True)
    borrower_email = serializers.EmailField(source="borrower.email", read_only=True)
    issued_by_email = serializers.EmailField(source="issued_by.email", read_only=True)
    destination_location_name = serializers.CharField(
        source="destination_location.name",
        read_only=True,
    )
    is_overdue = serializers.BooleanField(read_only=True)
    open_item_count = serializers.SerializerMethodField()

    class Meta:
        model = BorrowTransaction
        fields = (
            "id",
            "transaction_number",
            "borrower",
            "borrower_name",
            "borrower_email",
            "issued_by",
            "issued_by_email",
            "purpose",
            "destination_type",
            "destination_location",
            "destination_location_name",
            "external_destination",
            "checked_out_at",
            "due_at",
            "status",
            "notes",
            "is_overdue",
            "open_item_count",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_open_item_count(self, instance: BorrowTransaction) -> int:
        return sum(not item.is_returned for item in instance.items.all())


class CheckoutItemInputSerializer(serializers.Serializer[Any]):
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all())
    checkout_condition = serializers.CharField(required=False, allow_blank=True, default="")


class CheckoutRequestSerializer(serializers.Serializer[Any]):
    borrower = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True))
    items = CheckoutItemInputSerializer(many=True)
    purpose = serializers.CharField()
    due_at = serializers.DateTimeField()
    destination_type = serializers.ChoiceField(choices=DestinationType.choices)
    destination_location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    external_destination = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        if attrs["due_at"] <= timezone.now():
            raise serializers.ValidationError({"due_at": "Due date must be in the future."})
        if (
            attrs["destination_type"] == DestinationType.INSIDE_LAB
            and attrs.get("destination_location") is None
        ):
            raise serializers.ValidationError(
                {"destination_location": "Select the destination location."}
            )
        if (
            attrs["destination_type"] == DestinationType.OUTSIDE_LAB
            and not attrs.get("external_destination", "").strip()
        ):
            raise serializers.ValidationError(
                {"external_destination": "Enter the outside destination."}
            )
        return attrs


class ReturnItemInputSerializer(serializers.Serializer[Any]):
    item_id = serializers.UUIDField()
    return_condition = serializers.ChoiceField(choices=ReturnCondition.choices)
    return_notes = serializers.CharField(required=False, allow_blank=True, default="")


class ReturnRequestSerializer(serializers.Serializer[Any]):
    items = ReturnItemInputSerializer(many=True)
    return_location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.filter(is_active=True)
    )


class EquipmentMovementSerializer(serializers.ModelSerializer[EquipmentMovement]):
    equipment_id = serializers.CharField(source="equipment.equipment_id", read_only=True)
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    transaction_number = serializers.CharField(
        source="transaction.transaction_number",
        read_only=True,
    )
    from_location_name = serializers.CharField(source="from_location.name", read_only=True)
    to_location_name = serializers.CharField(source="to_location.name", read_only=True)
    from_custodian_email = serializers.EmailField(source="from_custodian.email", read_only=True)
    to_custodian_email = serializers.EmailField(source="to_custodian.email", read_only=True)
    moved_by_email = serializers.EmailField(source="moved_by.email", read_only=True)

    class Meta:
        model = EquipmentMovement
        fields = (
            "id",
            "equipment",
            "equipment_id",
            "equipment_name",
            "movement_type",
            "transaction",
            "transaction_number",
            "from_location",
            "from_location_name",
            "to_location",
            "to_location_name",
            "from_external_location",
            "to_external_location",
            "from_custodian",
            "from_custodian_email",
            "to_custodian",
            "to_custodian_email",
            "moved_by",
            "moved_by_email",
            "occurred_at",
            "notes",
        )
        read_only_fields = fields
