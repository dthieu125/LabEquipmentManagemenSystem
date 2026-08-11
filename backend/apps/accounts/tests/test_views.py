import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.mark.django_db
def test_current_user_requires_authentication(api_client: APIClient) -> None:
    response = api_client.get(reverse("accounts:current-user"))

    assert response.status_code == 401


@pytest.mark.django_db
def test_current_user_returns_profile(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)

    response = api_client.get(reverse("accounts:current-user"))

    assert response.status_code == 200
    assert response.json()["email"] == user.email


@pytest.mark.django_db
def test_email_login_and_token_refresh(api_client: APIClient, user: User) -> None:
    login_response = api_client.post(
        reverse("token_obtain_pair"),
        {"email": user.email, "password": "test-password"},
        format="json",
    )

    assert login_response.status_code == 200
    assert login_response.json()["access"]
    refresh_response = api_client.post(
        reverse("token_refresh"),
        {"refresh": login_response.json()["refresh"]},
        format="json",
    )
    assert refresh_response.status_code == 200
    assert refresh_response.json()["access"]


@pytest.mark.django_db
def test_user_directory_lists_active_users(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)

    response = api_client.get(reverse("accounts:user-directory"), {"search": user.email})

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["results"][0]["name"] == user.email


@pytest.mark.django_db
@override_settings(SELF_REGISTRATION_ENABLED=True, SELF_REGISTRATION_AUTO_ACTIVATE=False)
def test_public_registration_creates_account_pending_approval(api_client: APIClient) -> None:
    response = api_client.post(
        reverse("accounts:register"),
        {
            "email": "new.user@example.com",
            "display_name": "New User",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    assert response.json()["requires_approval"] is True
    created = User.objects.get(email="new.user@example.com")
    assert not created.is_active
    assert created.check_password("StrongPass123!")


@pytest.mark.django_db
@override_settings(SELF_REGISTRATION_ENABLED=True, SELF_REGISTRATION_AUTO_ACTIVATE=True)
def test_auto_activated_registration_receives_viewer_role(api_client: APIClient) -> None:
    response = api_client.post(
        reverse("accounts:register"),
        {
            "email": "viewer@example.com",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
        },
        format="json",
    )

    assert response.status_code == 201
    created = User.objects.get(email="viewer@example.com")
    assert created.is_active
    assert created.role_memberships.filter(role__name="Viewer").exists()
