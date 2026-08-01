from typing import Any

from apps.accounts.models import User
from apps.common.realtime import publish_realtime_event
from apps.notifications.models import Notification, NotificationLevel


def create_notification(
    *,
    recipient: User,
    title: str,
    message: str,
    level: str = NotificationLevel.INFO,
    link: str = "",
    source_type: str = "",
    source_id: Any = "",
) -> Notification:
    notification = Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        level=level,
        link=link,
        source_type=source_type,
        source_id=str(source_id) if source_id else "",
    )
    publish_realtime_event(
        event="notification.created",
        entity_type="notification",
        entity_id=notification.id,
        changes={
            "notification": {
                "id": str(notification.id),
                "level": notification.level,
                "title": notification.title,
                "message": notification.message,
                "link": notification.link,
                "is_read": False,
                "created_at": notification.created_at.isoformat(),
            }
        },
        audience_user_id=recipient.id,
        broadcast=False,
    )
    return notification
