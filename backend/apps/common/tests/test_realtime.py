import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.common.realtime import EQUIPMENT_EVENTS_GROUP, user_events_group
from config.asgi import application


@pytest.mark.django_db(transaction=True)
def test_authenticated_websocket_receives_equipment_events(user: User) -> None:
    token = str(AccessToken.for_user(user))

    async def scenario() -> None:
        communicator = WebsocketCommunicator(
            application,
            f"/ws/events/?token={token}",
            headers=[(b"origin", b"http://localhost")],
        )
        connected, _ = await communicator.connect()
        assert connected is True
        connected_event = await communicator.receive_json_from()
        assert connected_event["event"] == "realtime.connected"

        channel_layer = get_channel_layer()
        assert channel_layer is not None
        await channel_layer.group_send(
            EQUIPMENT_EVENTS_GROUP,
            {
                "type": "realtime.event",
                "payload": {
                    "event": "equipment.updated",
                    "entity_type": "equipment",
                    "entity_id": "equipment-1",
                    "changes": {"version": 2},
                },
            },
        )
        event = await communicator.receive_json_from()
        assert event["event"] == "equipment.updated"
        assert event["changes"]["version"] == 2
        await communicator.disconnect()

    async_to_sync(scenario)()


def test_anonymous_websocket_is_rejected() -> None:
    async def scenario() -> None:
        communicator = WebsocketCommunicator(
            application,
            "/ws/events/",
            headers=[(b"origin", b"http://localhost")],
        )
        connected, close_code = await communicator.connect()
        assert connected is False
        assert close_code == 4401

    async_to_sync(scenario)()


@pytest.mark.django_db(transaction=True)
def test_user_without_view_permission_receives_only_private_events(borrower: User) -> None:
    token = str(AccessToken.for_user(borrower))

    async def scenario() -> None:
        communicator = WebsocketCommunicator(
            application,
            f"/ws/events/?token={token}",
            headers=[(b"origin", b"http://localhost")],
        )
        connected, _ = await communicator.connect()
        assert connected is True
        await communicator.receive_json_from()

        channel_layer = get_channel_layer()
        assert channel_layer is not None
        payload = {
            "type": "realtime.event",
            "payload": {
                "event": "equipment.updated",
                "entity_type": "equipment",
                "entity_id": "equipment-1",
                "changes": {},
            },
        }
        await channel_layer.group_send(EQUIPMENT_EVENTS_GROUP, payload)
        assert await communicator.receive_nothing(timeout=0.1)

        await channel_layer.group_send(
            user_events_group(borrower.id),
            {
                "type": "realtime.event",
                "payload": {
                    "event": "notification.created",
                    "entity_type": "notification",
                    "entity_id": "notification-1",
                    "changes": {},
                },
            },
        )
        event = await communicator.receive_json_from()
        assert event["event"] == "notification.created"
        await communicator.disconnect()

    async_to_sync(scenario)()
