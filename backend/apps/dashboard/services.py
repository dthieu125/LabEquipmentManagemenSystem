from typing import Any

from django.db.models import Count, Q
from django.utils import timezone

from apps.common.models import AuditLog
from apps.custody.models import BorrowStatus, BorrowTransaction
from apps.inventory.models import Equipment, EquipmentStatus, LocationType


def get_dashboard_summary() -> dict[str, Any]:
    equipment = Equipment.objects.filter(archived_at__isnull=True)
    outside_filter = Q(current_external_location__gt="") | Q(
        current_location__location_type__in=(LocationType.EXTERNAL, LocationType.SERVICE)
    )
    inside_filter = Q(
        current_location__location_type__in=(LocationType.LAB, LocationType.STORAGE)
    ) & Q(current_external_location="")
    active_custody = BorrowTransaction.objects.filter(
        status__in=(BorrowStatus.OPEN, BorrowStatus.PARTIALLY_RETURNED)
    )

    raw_status_counts = {
        item["status"]: item["count"]
        for item in equipment.values("status").annotate(count=Count("id"))
    }
    status_labels = dict(EquipmentStatus.choices)
    by_status = [
        {
            "status": status,
            "label": status_labels.get(status, status.replace("_", " ").title()),
            "count": count,
        }
        for status, count in sorted(
            raw_status_counts.items(),
            key=lambda item: (-item[1], item[0]),
        )
    ]
    by_category = list(
        equipment.values("category", "category__name")
        .annotate(count=Count("id"))
        .order_by("-count", "category__name")[:10]
    )
    by_location = list(
        equipment.filter(current_location__isnull=False)
        .values("current_location", "current_location__name", "current_location__location_type")
        .annotate(count=Count("id"))
        .order_by("-count", "current_location__name")[:10]
    )

    owner_records = (
        equipment.filter(owner__isnull=False)
        .select_related("owner", "current_location")
        .order_by("owner__display_name", "equipment_id")
    )
    owners: dict[str, dict[str, Any]] = {}
    for item in owner_records:
        owner = item.owner
        if owner is None:
            continue
        key = str(owner.id)
        entry = owners.setdefault(
            key,
            {
                "user_id": key,
                "name": owner.display_name or owner.get_full_name() or owner.email,
                "email": owner.email,
                "equipment": [],
            },
        )
        entry["equipment"].append(
            {
                "id": str(item.id),
                "equipment_id": item.equipment_id,
                "name": item.name,
                "destination": item.current_external_location
                or (item.current_location.name if item.current_location else "Unassigned"),
            }
        )
    owner_list = sorted(
        ({**entry, "equipment_count": len(entry["equipment"])} for entry in owners.values()),
        key=lambda entry: (-entry["equipment_count"], entry["name"]),
    )
    by_owner = [
        {"owner_id": entry["user_id"], "label": entry["name"], "count": entry["equipment_count"]}
        for entry in owner_list
    ]

    recent_activity = [
        {
            "id": str(item.id),
            "action": item.action,
            "entity_type": item.entity_type,
            "entity_id": item.entity_id,
            "actor_email": item.actor.email if item.actor else None,
            "changes": item.changes,
            "created_at": item.created_at.isoformat(),
        }
        for item in AuditLog.objects.select_related("actor").all()[:12]
    ]

    return {
        "metrics": {
            "total_equipment": equipment.count(),
            "available_equipment": equipment.filter(status=EquipmentStatus.AVAILABLE).count(),
            "checked_out_equipment": equipment.filter(status=EquipmentStatus.CHECKED_OUT).count(),
            "outside_lab_equipment": equipment.filter(outside_filter).distinct().count(),
            "inside_lab_equipment": equipment.filter(inside_filter).distinct().count(),
            "unassigned_equipment": equipment.filter(
                current_location__isnull=True,
                current_external_location="",
            ).count(),
            "category_count": equipment.values("category").distinct().count(),
            "owner_count": equipment.filter(owner__isnull=False).values("owner").distinct().count(),
            "active_borrowers": active_custody.values("borrower").distinct().count(),
            "overdue_transactions": active_custody.filter(due_at__lt=timezone.now()).count(),
        },
        "by_status": by_status,
        "by_category": [
            {
                "category_id": str(item["category"]),
                "label": item["category__name"],
                "count": item["count"],
            }
            for item in by_category
        ],
        "by_location": [
            {
                "location_id": str(item["current_location"]),
                "label": item["current_location__name"],
                "location_type": item["current_location__location_type"],
                "count": item["count"],
            }
            for item in by_location
        ],
        "by_owner": by_owner,
        "owners": owner_list,
        "recent_activity": recent_activity,
        "generated_at": timezone.now().isoformat(),
    }
