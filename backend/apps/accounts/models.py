import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.accounts.managers import UserManager


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None  # type: ignore[assignment]
    email = models.EmailField("email address", unique=True)
    display_name = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects = UserManager()  # type: ignore[misc, assignment]

    class Meta:
        ordering = ("email",)

    def __str__(self) -> str:
        return self.display_name or self.email


class BusinessPermission(models.Model):
    key = models.CharField(max_length=100, primary_key=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    group = models.CharField(max_length=80, db_index=True)

    class Meta:
        ordering = ("group", "name")

    def __str__(self) -> str:
        return self.name


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    permissions: Any = models.ManyToManyField(
        BusinessPermission,
        through="RolePermission",
        related_name="roles",
    )
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permission_links")
    permission = models.ForeignKey(
        BusinessPermission,
        on_delete=models.CASCADE,
        related_name="role_links",
    )

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("role", "permission"),
                name="unique_role_business_permission",
            )
        ]


class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="role_memberships")
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="user_memberships")
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=("user", "role"), name="unique_user_role")
        ]


class PermissionOverrideEffect(models.TextChoices):
    ALLOW = "allow", "Allow"
    DENY = "deny", "Deny"


class UserPermissionOverride(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="permission_overrides")
    permission = models.ForeignKey(
        BusinessPermission,
        on_delete=models.CASCADE,
        related_name="user_overrides",
    )
    effect = models.CharField(max_length=10, choices=PermissionOverrideEffect.choices)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("user", "permission"),
                name="unique_user_permission_override",
            )
        ]


class AdminProxyDesignation(models.Model):
    """The single active application-wide administrator proxy."""

    singleton = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="admin_proxy_designation",
    )
    delegated_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="admin_proxy_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "administrator proxy designation"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(singleton=1),
                name="single_admin_proxy_slot",
            )
        ]

    def __str__(self) -> str:
        return f"Administrator proxy: {self.user}"
