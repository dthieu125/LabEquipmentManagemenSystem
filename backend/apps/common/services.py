from typing import Any

from django.contrib.auth import get_user_model

from apps.common.models import AuditLog
from apps.common.realtime import publish_realtime_event

User = get_user_model()


def record_audit(
    *,
    actor: Any,
    action: str,
    entity_type: str,
    entity_id: Any,
    changes: dict[str, Any] | None = None,
) -> AuditLog:
    audit_log = AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        changes=changes or {},
    )
    publish_realtime_event(
        event=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=changes,
    )
    return audit_log
