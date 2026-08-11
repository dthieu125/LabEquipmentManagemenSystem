from typing import Any
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.common.models import AuditLog


@pytest.mark.django_db
def test_api_root_is_public(api_client: APIClient) -> None:
    response = api_client.get(reverse("common:api-root"))

    assert response.status_code == 200
    assert response.json()["version"] == "v1"


@pytest.mark.django_db
def test_health_check_reports_database(api_client: APIClient) -> None:
    response = api_client.get(reverse("common:health"))

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "available"}


@pytest.mark.django_db
def test_health_check_reports_database_failure(api_client: APIClient) -> None:
    with patch("apps.common.views.connection.cursor", side_effect=RuntimeError):
        response = api_client.get(reverse("common:health"))

    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "unavailable"}


@override_settings(APP_VERSION="release-42", APP_VERSION_POLL_INTERVAL_SECONDS=30)
def test_release_info_is_public(api_client: APIClient) -> None:
    response = api_client.get(reverse("common:release-info"))

    assert response.status_code == 200
    assert response.json()["version"] == "release-42"
    assert response.json()["poll_interval_seconds"] == 30


@pytest.mark.django_db
@override_settings(
    APP_VERSION="release-42",
    APP_PREVIOUS_STABLE_VERSION="release-41",
    DEPLOYMENT_ROLLBACK_WEBHOOK_URL="https://deploy.example.test/rollback",
    DEPLOYMENT_ROLLBACK_WEBHOOK_TOKEN="secret-token",
)
@patch("apps.common.releases.urlopen")
def test_administrator_can_dispatch_previous_release_rollback(
    mocked_urlopen: Any,
    api_client: APIClient,
    user: User,
) -> None:
    mocked_response = mocked_urlopen.return_value.__enter__.return_value
    mocked_response.status = 202
    mocked_response.read.return_value = b'{"accepted": true}'
    api_client.force_authenticate(user=user)

    response = api_client.post(
        reverse("common:release-rollback"),
        {"target_version": "release-41"},
        format="json",
    )

    assert response.status_code == 202, response.json()
    assert AuditLog.objects.filter(action="release.rollback_requested").exists()
    request = mocked_urlopen.call_args.args[0]
    assert request.get_header("Authorization") == "Bearer secret-token"


@pytest.mark.django_db
def test_non_administrator_cannot_manage_releases(
    api_client: APIClient,
    borrower: User,
) -> None:
    api_client.force_authenticate(user=borrower)

    response = api_client.get(reverse("common:release-management"))

    assert response.status_code == 403
