from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.common.models import TimeStampedModel, UUIDModel
from apps.inventory.models import Equipment, Location


class BorrowStatus(models.TextChoices):
    OPEN = "open", "Open"
    PARTIALLY_RETURNED = "partially_returned", "Partially Returned"
    RETURNED = "returned", "Returned"


class DestinationType(models.TextChoices):
    INSIDE_LAB = "inside_lab", "Inside Lab"
    OUTSIDE_LAB = "outside_lab", "Outside Lab"


class ReturnCondition(models.TextChoices):
    GOOD = "good", "Good"
    DAMAGED = "damaged", "Damaged"
    NEEDS_INSPECTION = "needs_inspection", "Needs Inspection"


class MovementType(models.TextChoices):
    CHECKOUT = "checkout", "Checkout"
    RETURN = "return", "Return"
    RELOCATION = "relocation", "Relocation"


class BorrowTransaction(UUIDModel, TimeStampedModel):
    transaction_number = models.CharField(max_length=40, unique=True)
    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="borrow_transactions",
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="issued_borrow_transactions",
    )
    purpose = models.TextField()
    destination_type = models.CharField(max_length=20, choices=DestinationType.choices)
    destination_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="borrow_destinations",
    )
    external_destination = models.CharField(max_length=250, blank=True)
    checked_out_at = models.DateTimeField(default=timezone.now, db_index=True)
    due_at = models.DateTimeField(db_index=True)
    status = models.CharField(
        max_length=30,
        choices=BorrowStatus.choices,
        default=BorrowStatus.OPEN,
        db_index=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ("-checked_out_at",)
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("borrower", "status")),
            models.Index(fields=("status", "due_at")),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(due_at__gt=F("checked_out_at")),
                name="borrow_due_after_checkout",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        destination_type=DestinationType.INSIDE_LAB,
                        destination_location__isnull=False,
                        external_destination="",
                    )
                    | (
                        Q(
                            destination_type=DestinationType.OUTSIDE_LAB,
                            destination_location__isnull=True,
                        )
                        & ~Q(external_destination="")
                    )
                ),
                name="borrow_destination_consistent",
            ),
        ]

    @property
    def is_overdue(self) -> bool:
        return self.status != BorrowStatus.RETURNED and self.due_at < timezone.now()

    def __str__(self) -> str:
        return self.transaction_number


class BorrowTransactionItem(UUIDModel, TimeStampedModel):
    transaction = models.ForeignKey(
        BorrowTransaction,
        on_delete=models.PROTECT,
        related_name="items",
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="borrow_items",
    )
    checkout_condition = models.TextField(blank=True)
    returned_at = models.DateTimeField(null=True, blank=True, db_index=True)
    return_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="returned_borrow_items",
    )
    return_condition = models.CharField(
        max_length=30,
        choices=ReturnCondition.choices,
        blank=True,
    )
    return_notes = models.TextField(blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_borrow_items",
    )

    class Meta:
        ordering = ("created_at",)
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("transaction", "equipment"),
                name="unique_equipment_per_borrow_transaction",
            ),
            models.UniqueConstraint(
                fields=("equipment",),
                condition=Q(returned_at__isnull=True),
                name="unique_open_checkout_per_equipment",
            ),
        ]

    @property
    def is_returned(self) -> bool:
        return self.returned_at is not None

    def __str__(self) -> str:
        return f"{self.transaction.transaction_number} - {self.equipment.equipment_id}"


class EquipmentMovement(UUIDModel):
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    transaction = models.ForeignKey(
        BorrowTransaction,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements",
    )
    from_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements_from",
    )
    to_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements_to",
    )
    from_external_location = models.CharField(max_length=250, blank=True)
    to_external_location = models.CharField(max_length=250, blank=True)
    from_custodian = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements_from_custody",
    )
    to_custodian = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements_to_custody",
    )
    moved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="recorded_equipment_movements",
    )
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ("-occurred_at",)
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=("equipment", "-occurred_at")),
            models.Index(fields=("transaction", "occurred_at")),
        ]

    def __str__(self) -> str:
        return f"{self.equipment.equipment_id} - {self.get_movement_type_display()}"
