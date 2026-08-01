import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.notifications.services import create_notification


@pytest.mark.django_db
def test_notification_endpoints_require_authentication(api_client: APIClient) -> None:
    assert api_client.get(reverse("notifications:notification-list")).status_code == 401


@pytest.mark.django_db
def test_user_can_list_and_mark_only_own_notifications(
    api_client: APIClient,
    user: User,
    borrower: User,
) -> None:
    first = create_notification(
        recipient=user,
        title="Import ready",
        message="Two equipment records were created.",
        link="/import",
    )
    create_notification(
        recipient=user,
        title="Export ready",
        message="Your export can be downloaded.",
        link="/exports",
    )
    create_notification(
        recipient=borrower,
        title="Private borrower notification",
        message="This belongs to another user.",
    )
    api_client.force_authenticate(user=user)

    listing = api_client.get(reverse("notifications:notification-list"))
    statistics = api_client.get(reverse("notifications:notification-statistics"))
    marked = api_client.post(reverse("notifications:notification-mark-read", args=(first.id,)))
    unread = api_client.get(reverse("notifications:notification-list"), {"unread": "true"})
    all_marked = api_client.post(reverse("notifications:notification-mark-all-read"))

    assert listing.status_code == 200
    assert listing.json()["count"] == 2
    assert statistics.json() == {"unread_count": 2, "total_count": 2}
    assert marked.json()["is_read"] is True
    assert unread.json()["count"] == 1
    assert all_marked.json() == {"updated": 1}
    assert Notification.objects.filter(recipient=user, read_at__isnull=True).count() == 0
    assert Notification.objects.filter(recipient=borrower, read_at__isnull=True).count() == 1
