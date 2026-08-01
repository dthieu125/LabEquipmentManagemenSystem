from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework.test import APIClient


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
