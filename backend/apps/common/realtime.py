import json
from typing import Any

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

EQUIPMENT_EVENTS_GROUP = "equipment_events"


def user_events_group(user_id: Any) -> str:
    return f"user_{user_id}"


def publish_realtime_event(
    *,
    event: str,
    entity_type: str,
    entity_id: Any,
    changes: dict[str, Any] | None = None,
    audience_user_id: Any | None = None,
    broadcast: bool = True,
) -> None:
    payload = json.loads(
        json.dumps(
            {
                "event": event,
                "entity_type": entity_type,
                "entity_id": str(entity_id),
                "changes": changes or {},
                "occurred_at": timezone.now().isoformat(),
            },
            cls=DjangoJSONEncoder,
        )
    )

    def send_event() -> None:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        groups: list[str] = []
        if broadcast:
            groups.append(EQUIPMENT_EVENTS_GROUP)
        if audience_user_id is not None:
            groups.append(user_events_group(audience_user_id))
        for group_name in groups:
            async_to_sync(channel_layer.group_send)(
                group_name,
                {"type": "realtime.event", "payload": payload},
            )

    transaction.on_commit(send_event)
