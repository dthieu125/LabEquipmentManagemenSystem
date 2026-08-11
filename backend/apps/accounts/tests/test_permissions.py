import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import (
    AdminProxyDesignation,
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


@pytest.mark.django_db
def test_administrator_can_assign_replace_and_revoke_single_proxy(
    api_client: APIClient,
    user: User,
    borrower: User,
) -> None:
    second_proxy = User.objects.create_user(
        email="second-proxy@example.com",
        password="test-password",
    )
    api_client.force_authenticate(user=user)
    proxy_url = reverse("accounts:admin-proxy")

    assigned = api_client.put(proxy_url, {"user_id": str(borrower.id)}, format="json")
    replaced = api_client.put(proxy_url, {"user_id": str(second_proxy.id)}, format="json")

    assert assigned.status_code == 200, assigned.json()
    assert replaced.status_code == 200, replaced.json()
    assert AdminProxyDesignation.objects.count() == 1
    assert AdminProxyDesignation.objects.get().user == second_proxy
    assert "settings.manage" in effective_permissions(second_proxy)
    assert api_client.delete(proxy_url).status_code == 204
    assert not AdminProxyDesignation.objects.exists()


@pytest.mark.django_db
def test_admin_proxy_cannot_delegate_another_proxy(
    api_client: APIClient,
    user: User,
    borrower: User,
) -> None:
    AdminProxyDesignation.objects.create(user=borrower, delegated_by=user)
    candidate = User.objects.create_user(email="candidate@example.com", password="test-password")
    api_client.force_authenticate(user=borrower)

    response = api_client.put(
        reverse("accounts:admin-proxy"),
        {"user_id": str(candidate.id)},
        format="json",
    )

    assert response.status_code == 403
    assert AdminProxyDesignation.objects.get().user == borrower
