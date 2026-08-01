from typing import Any

from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import (
    BusinessPermission,
    PermissionOverrideEffect,
    Role,
    RolePermission,
    User,
    UserPermissionOverride,
    UserRole,
)
from apps.accounts.services import (
    effective_permissions,
    ensure_final_administrator,
)


class CurrentUserSerializer(serializers.ModelSerializer[User]):
    permissions = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "display_name",
            "first_name",
            "last_name",
            "is_staff",
            "is_superuser",
            "permissions",
            "roles",
        )
        read_only_fields = fields

    def get_permissions(self, instance: User) -> list[str]:
        return sorted(effective_permissions(instance))

    def get_roles(self, instance: User) -> list[str]:
        return list(
            instance.role_memberships.filter(role__is_active=True)
            .order_by("role__name")
            .values_list("role__name", flat=True)
        )


class UserDirectorySerializer(serializers.ModelSerializer[User]):
    name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "first_name", "last_name", "name")
        read_only_fields = fields

    def get_name(self, instance: User) -> str:
        return instance.display_name or instance.get_full_name() or instance.email


class BusinessPermissionSerializer(serializers.ModelSerializer[BusinessPermission]):
    class Meta:
        model = BusinessPermission
        fields = ("key", "name", "description", "group")
        read_only_fields = fields


class RoleSerializer(serializers.ModelSerializer[Role]):
    permission_keys = serializers.PrimaryKeyRelatedField(
        source="permissions",
        queryset=BusinessPermission.objects.all(),
        many=True,
        required=False,
    )
    user_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Role
        fields = (
            "id",
            "name",
            "description",
            "permission_keys",
            "is_system",
            "is_active",
            "user_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "is_system", "created_at", "updated_at")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if self.instance is None or self.instance.name != "System Administrator":
            return attrs
        if attrs.get("name", self.instance.name) != self.instance.name:
            raise serializers.ValidationError("The System Administrator role cannot be renamed.")
        if attrs.get("is_active", self.instance.is_active) is not True:
            raise serializers.ValidationError("The System Administrator role must remain active.")
        permissions = attrs.get("permissions")
        if permissions is not None:
            current_keys = set(self.instance.permissions.values_list("key", flat=True))
            next_keys = {permission.key for permission in permissions}
            if current_keys != next_keys:
                raise serializers.ValidationError(
                    "The System Administrator permission set cannot be changed."
                )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> Role:
        permissions = validated_data.pop("permissions", [])
        role = super().create(validated_data)
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=permission) for permission in permissions]
        )
        return role

    @transaction.atomic
    def update(self, instance: Role, validated_data: dict[str, Any]) -> Role:
        permissions = validated_data.pop("permissions", None)
        role = super().update(instance, validated_data)
        if permissions is not None:
            role.permission_links.all().delete()
            RolePermission.objects.bulk_create(
                [RolePermission(role=role, permission=permission) for permission in permissions]
            )
        return role


class UserPermissionOverrideSerializer(serializers.ModelSerializer[UserPermissionOverride]):
    permission_key = serializers.CharField(source="permission_id", read_only=True)

    class Meta:
        model = UserPermissionOverride
        fields = ("permission_key", "effect", "updated_at")
        read_only_fields = fields


class AccessUserSerializer(serializers.ModelSerializer[User]):
    role_ids = serializers.PrimaryKeyRelatedField(
        source="assigned_roles",
        queryset=Role.objects.filter(is_active=True),
        many=True,
        write_only=True,
        required=False,
    )
    roles = serializers.SerializerMethodField()
    overrides = UserPermissionOverrideSerializer(
        source="permission_overrides",
        many=True,
        read_only=True,
    )
    permission_overrides = serializers.DictField(
        child=serializers.ChoiceField(choices=PermissionOverrideEffect.choices, allow_null=True),
        write_only=True,
        required=False,
    )
    effective_permissions = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False, min_length=10)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "display_name",
            "first_name",
            "last_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "password",
            "role_ids",
            "roles",
            "overrides",
            "permission_overrides",
            "effective_permissions",
            "last_login",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "is_staff",
            "is_superuser",
            "last_login",
            "created_at",
            "updated_at",
        )

    def get_roles(self, instance: User) -> list[dict[str, str]]:
        return [
            {"id": str(membership.role_id), "name": membership.role.name}
            for membership in instance.role_memberships.select_related("role").all()
        ]

    def get_effective_permissions(self, instance: User) -> list[str]:
        return sorted(effective_permissions(instance))

    def validate_permission_overrides(self, value: dict[str, Any]) -> dict[str, Any]:
        unknown = set(value) - set(BusinessPermission.objects.values_list("key", flat=True))
        if unknown:
            raise serializers.ValidationError(f"Unknown permissions: {', '.join(sorted(unknown))}.")
        return value

    @transaction.atomic
    def create(self, validated_data: dict[str, Any]) -> User:
        roles = validated_data.pop("assigned_roles", [])
        overrides = validated_data.pop("permission_overrides", {})
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "A password is required."})
        user = User.objects.create_user(password=password, **validated_data)
        UserRole.objects.bulk_create([UserRole(user=user, role=role) for role in roles])
        self._sync_overrides(user, overrides)
        return user

    @transaction.atomic
    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        roles = validated_data.pop("assigned_roles", None)
        overrides = validated_data.pop("permission_overrides", None)
        password = validated_data.pop("password", None)
        role_ids = (
            [role.id for role in roles]
            if roles is not None
            else list(instance.role_memberships.values_list("role_id", flat=True))
        )
        next_active = validated_data.get("is_active", instance.is_active)
        ensure_final_administrator(target=instance, next_active=next_active, role_ids=role_ids)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=("password",))
        if roles is not None:
            user.role_memberships.all().delete()
            UserRole.objects.bulk_create([UserRole(user=user, role=role) for role in roles])
        if overrides is not None:
            self._sync_overrides(user, overrides)
        return user

    def _sync_overrides(self, user: User, overrides: dict[str, Any]) -> None:
        for permission_key, effect in overrides.items():
            if effect is None:
                UserPermissionOverride.objects.filter(
                    user=user,
                    permission_id=permission_key,
                ).delete()
            else:
                UserPermissionOverride.objects.update_or_create(
                    user=user,
                    permission_id=permission_key,
                    defaults={"effect": effect},
                )
