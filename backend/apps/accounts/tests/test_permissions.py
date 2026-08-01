import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import (
    BusinessPermission,
    PermissionOverrideEffect,
    Role,
    RolePermission,
    User,
    UserPermissionOverride,
    UserRole,
)
from apps.accounts.services import effective_permissions, has_capability


@pytest.mark.django_db
def test_explicit_deny_overrides_role_permission(borrower: User) -> None:
    viewer = Role.objects.get(name="Viewer")
    UserRole.objects.create(user=borrower, role=viewer)
    permission = BusinessPermission.objects.get(key="equipment.view")
    UserPermissionOverride.objects.create(
        user=borrower,
        permission=permission,
        effect=PermissionOverrideEffect.DENY,
    )

    assert not has_capability(borrower, "equipment.view")
    assert "dashboard.view" in effective_permissions(borrower)


@pytest.mark.django_db
def test_explicit_allow_grants_permission_without_role(borrower: User) -> None:
    permission = BusinessPermission.objects.get(key="data.import")
    UserPermissionOverride.objects.create(
        user=borrower,
        permission=permission,
        effect=PermissionOverrideEffect.ALLOW,
    )

    assert has_capability(borrower, "data.import")


@pytest.mark.django_db
def test_access_user_api_assigns_roles_and_overrides(
    api_client: APIClient,
    user: User,
    borrower: User,
) -> None:
    api_client.force_authenticate(user=user)
    viewer = Role.objects.get(name="Viewer")

    response = api_client.patch(
        reverse("accounts:access-user-detail", args=(borrower.id,)),
        {
            "role_ids": [str(viewer.id)],
            "permission_overrides": {"equipment.view": "deny", "data.import": "allow"},
        },
        format="json",
    )

    assert response.status_code == 200, response.json()
    assert response.json()["roles"] == [{"id": str(viewer.id), "name": viewer.name}]
    assert "equipment.view" not in response.json()["effective_permissions"]
    assert "data.import" in response.json()["effective_permissions"]


@pytest.mark.django_db
def test_final_active_administrator_cannot_be_deactivated(api_client: APIClient) -> None:
    administrator_role = Role.objects.get(name="System Administrator")
    administrator = User.objects.create_user(
        email="only-admin@example.com",
        password="test-password",
    )
    UserRole.objects.create(user=administrator, role=administrator_role)
    api_client.force_authenticate(user=administrator)

    response = api_client.patch(
        reverse("accounts:access-user-detail", args=(administrator.id,)),
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 400
    administrator.refresh_from_db()
    assert administrator.is_active


@pytest.mark.django_db
def test_system_administrator_role_is_protected(api_client: APIClient, user: User) -> None:
    api_client.force_authenticate(user=user)
    administrator_role = Role.objects.get(name="System Administrator")

    response = api_client.patch(
        reverse("accounts:role-detail", args=(administrator_role.id,)),
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 400
    administrator_role.refresh_from_db()
    assert administrator_role.is_active


@pytest.mark.django_db
def test_user_manager_cannot_assign_roles_without_role_permission(
    api_client: APIClient,
    borrower: User,
) -> None:
    manager = User.objects.create_user(email="user-manager@example.com", password="test-password")
    manager_role = Role.objects.create(name="User Manager Test")
    RolePermission.objects.create(
        role=manager_role,
        permission=BusinessPermission.objects.get(key="users.manage"),
    )
    UserRole.objects.create(user=manager, role=manager_role)
    viewer = Role.objects.get(name="Viewer")
    api_client.force_authenticate(user=manager)

    response = api_client.patch(
        reverse("accounts:access-user-detail", args=(borrower.id,)),
        {"role_ids": [str(viewer.id)]},
        format="json",
    )

    assert response.status_code == 403
    assert not borrower.role_memberships.exists()


@pytest.mark.django_db
def test_role_manager_cannot_assign_permissions_without_permission_capability(
    api_client: APIClient,
) -> None:
    manager = User.objects.create_user(email="role-manager@example.com", password="test-password")
    manager_role = Role.objects.create(name="Role Manager Test")
    RolePermission.objects.create(
        role=manager_role,
        permission=BusinessPermission.objects.get(key="roles.manage"),
    )
    UserRole.objects.create(user=manager, role=manager_role)
    api_client.force_authenticate(user=manager)

    response = api_client.post(
        reverse("accounts:role-list"),
        {
            "name": "Escalated Role",
            "permission_keys": ["permissions.manage"],
        },
        format="json",
    )

    assert response.status_code == 403
    assert not Role.objects.filter(name="Escalated Role").exists()
