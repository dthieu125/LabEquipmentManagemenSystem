from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer[Notification]):
    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = (
            "id",
            "level",
            "title",
            "message",
            "link",
            "source_type",
            "source_id",
            "read_at",
            "is_read",
            "created_at",
        )
        read_only_fields = fields
