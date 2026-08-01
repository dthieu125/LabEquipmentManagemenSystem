from typing import Any, cast

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth.models import AnonymousUser

from apps.accounts.models import User
from apps.accounts.services import has_capability
from apps.common.realtime import EQUIPMENT_EVENTS_GROUP, user_events_group


class RealtimeEventsConsumer(AsyncJsonWebsocketConsumer):
    joined_equipment_events = False

    async def connect(self) -> None:
        user = self.scope.get("user", AnonymousUser())
        if not getattr(user, "is_authenticated", False):
            await self.close(code=4401)
            return
        authenticated_user = cast(User, user)
        self.joined_equipment_events = await self._can_view_equipment_events(authenticated_user)
        if self.joined_equipment_events:
            await self.channel_layer.group_add(EQUIPMENT_EVENTS_GROUP, self.channel_name)
        await self.channel_layer.group_add(
            user_events_group(authenticated_user.id),
            self.channel_name,
        )
        await self.accept()
        await self.send_json(
            {
                "event": "realtime.connected",
                "entity_type": "connection",
                "entity_id": str(authenticated_user.id),
                "changes": {},
            }
        )

    async def disconnect(self, close_code: int) -> None:
        user = self.scope.get("user", AnonymousUser())
        if getattr(user, "is_authenticated", False):
            authenticated_user = cast(User, user)
            if self.joined_equipment_events:
                await self.channel_layer.group_discard(EQUIPMENT_EVENTS_GROUP, self.channel_name)
            await self.channel_layer.group_discard(
                user_events_group(authenticated_user.id),
                self.channel_name,
            )

    async def realtime_event(self, event: dict[str, Any]) -> None:
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _can_view_equipment_events(self, user: User) -> bool:
        return has_capability(user, "equipment.view") or has_capability(user, "dashboard.view")
