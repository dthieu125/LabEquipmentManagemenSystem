from typing import Any

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.accounts.models import AdminProxyDesignation, PermissionOverrideEffect, Role, User
from apps.common.services import record_audit


def effective_permissions(user: User) -> set[str]:
    if not user.is_active:
        return set()
    if user.is_superuser or is_admin_proxy(user):
        from apps.accounts.capabilities import ALL_PERMISSION_KEYS

        return set(ALL_PERMISSION_KEYS)
    granted = set(
        user.role_memberships.filter(role__is_active=True).values_list(
            "role__permission_links__permission_id",
            flat=True,
        )
    )
    overrides = dict(user.permission_overrides.values_list("permission_id", "effect"))
    granted.update(
        key for key, effect in overrides.items() if effect == PermissionOverrideEffect.ALLOW
    )
    granted.difference_update(
        key for key, effect in overrides.items() if effect == PermissionOverrideEffect.DENY
    )
    return {key for key in granted if key is not None}


def has_capability(user: User, permission_key: str) -> bool:
    return permission_key in effective_permissions(user)


def is_administrator(user: User) -> bool:
    """Return true for permanent administrators, excluding delegated proxies."""

    if not user.is_active:
        return False
    return (
        user.is_superuser
        or user.role_memberships.filter(
            role__name="System Administrator",
            role__is_active=True,
        ).exists()
    )


def is_admin_proxy(user: User) -> bool:
    return user.is_active and AdminProxyDesignation.objects.filter(user=user).exists()


@transaction.atomic
def ensure_final_administrator(*, target: User, next_active: bool, role_ids: list[Any]) -> None:
    if next_active and target.is_superuser:
        return
    administrator_role = Role.objects.filter(name="System Administrator", is_active=True).first()
    target_is_admin = target.is_superuser or (
        administrator_role is not None
        and target.role_memberships.filter(role=administrator_role).exists()
    )
    next_is_admin = next_active and (
        target.is_superuser
        or (administrator_role is not None and administrator_role.id in role_ids)
    )
    if target_is_admin and not next_is_admin:
        other_superusers = User.objects.filter(is_active=True, is_superuser=True).exclude(
            pk=target.pk
        )
        other_role_admins = User.objects.filter(
            is_active=True,
            role_memberships__role=administrator_role,
        ).exclude(pk=target.pk)
        if not other_superusers.exists() and not other_role_admins.exists():
            raise ValidationError("The final active administrator cannot be removed.")


def audit_access_change(
    *,
    actor: User,
    target: User,
    action: str,
    changes: dict[str, Any],
) -> None:
    record_audit(
        actor=actor,
        action=action,
        entity_type="user",
        entity_id=target.id,
        changes=changes,
    )
