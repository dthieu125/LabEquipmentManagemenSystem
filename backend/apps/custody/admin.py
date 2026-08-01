from django.contrib import admin

from apps.custody.models import BorrowTransaction, BorrowTransactionItem, EquipmentMovement


class BorrowTransactionItemInline(admin.TabularInline):
    model = BorrowTransactionItem
    extra = 0
    readonly_fields = ("equipment", "returned_at", "received_by")


@admin.register(BorrowTransaction)
class BorrowTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_number",
        "borrower",
        "status",
        "checked_out_at",
        "due_at",
    )
    list_filter = ("status", "destination_type")
    search_fields = ("transaction_number", "borrower__email", "purpose")
    inlines = (BorrowTransactionItemInline,)


@admin.register(EquipmentMovement)
class EquipmentMovementAdmin(admin.ModelAdmin):
    list_display = ("occurred_at", "equipment", "movement_type", "from_location", "to_location")
    list_filter = ("movement_type",)
    search_fields = ("equipment__equipment_id", "transaction__transaction_number")
    readonly_fields = tuple(field.name for field in EquipmentMovement._meta.fields)
