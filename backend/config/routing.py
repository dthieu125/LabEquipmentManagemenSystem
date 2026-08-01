from django.urls import URLPattern, URLResolver, path

from apps.common.consumers import RealtimeEventsConsumer

websocket_urlpatterns: list[URLPattern | URLResolver] = [
    path("ws/events/", RealtimeEventsConsumer.as_asgi()),
]
