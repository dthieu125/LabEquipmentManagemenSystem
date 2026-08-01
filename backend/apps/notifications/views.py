from typing import Any, cast

from django.db.models import QuerySet
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationSerializer


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[Notification],
):
    serializer_class = NotificationSerializer
    permission_classes = (IsAuthenticated,)
    queryset = Notification.objects.none()
    ordering = ("-created_at",)

    def get_queryset(self) -> QuerySet[Notification]:
        user = cast(User, self.request.user)
        queryset = Notification.objects.filter(recipient=user)
        unread = self.request.query_params.get("unread")
        if unread == "true":
            queryset = queryset.filter(read_at__isnull=True)
        return queryset

    @action(detail=True, methods=("post",), url_path="mark-read")
    def mark_read(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=("read_at",))
        return Response(self.get_serializer(notification).data)

    @action(detail=False, methods=("post",), url_path="mark-all-read")
    def mark_all_read(self, request: Request) -> Response:
        updated = self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"updated": updated})

    @action(detail=False, methods=("get",))
    def statistics(self, request: Request) -> Response:
        queryset = self.get_queryset()
        return Response(
            {
                "unread_count": queryset.filter(read_at__isnull=True).count(),
                "total_count": queryset.count(),
            },
            status=status.HTTP_200_OK,
        )
