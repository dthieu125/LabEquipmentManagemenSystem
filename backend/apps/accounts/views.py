from typing import Any, ClassVar, cast

from django.conf import settings
from django.db import transaction
from django.db.models import Count, QuerySet
from rest_framework import filters, mixins, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import CreateAPIView, ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import AdminProxyDesignation, BusinessPermission, Role, User
from apps.accounts.permissions import HasBusinessPermission
from apps.accounts.serializers import (
    AccessUserSerializer,
    AdminProxyAssignmentSerializer,
    AdminProxySerializer,
    BusinessPermissionSerializer,
    CurrentUserSerializer,
    RegistrationSerializer,
    RoleSerializer,
    UserDirectorySerializer,
)
from apps.accounts.services import audit_access_change, has_capability, is_administrator


def _require_field_capability(
    *,
    request: Request,
    field_name: str,
    permission_key: str,
) -> None:
    if field_name in request.data and not has_capability(cast(User, request.user), permission_key):
        raise PermissionDenied(
            f"The {permission_key} permission is required to change {field_name}."
        )


class CurrentUserView(RetrieveAPIView[User]):
    permission_classes = (IsAuthenticated,)
    serializer_class = CurrentUserSerializer

    def get_object(self) -> User:
        request: Request = self.request
        return request.user  # type: ignore[return-value]


class RegistrationView(CreateAPIView[User]):
    permission_classes = (AllowAny,)
    authentication_classes = ()
    serializer_class = RegistrationSerializer

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        if not settings.SELF_REGISTRATION_ENABLED:
            return Response(
                {"detail": "Account registration is currently disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)


class AdminProxyView(RetrieveAPIView[AdminProxyDesignation]):
    permission_classes = (IsAuthenticated,)
    serializer_class = AdminProxySerializer

    def _require_administrator(self) -> User:
        actor = cast(User, self.request.user)
        if not is_administrator(actor):
            raise PermissionDenied("Only a permanent administrator can manage the admin proxy.")
        return actor

    def get_object(self) -> AdminProxyDesignation:
        self._require_administrator()
        designation = AdminProxyDesignation.objects.select_related("user", "delegated_by").first()
        if designation is None:
            raise AdminProxyDesignation.DoesNotExist
        return designation

    def retrieve(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        self._require_administrator()
        designation = AdminProxyDesignation.objects.select_related("user", "delegated_by").first()
        if designation is None:
            return Response({"proxy": None})
        return Response({"proxy": self.get_serializer(designation).data})

    @transaction.atomic
    def put(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        actor = self._require_administrator()
        assignment = AdminProxyAssignmentSerializer(
            data=request.data,
            context={"request": request},
        )
        assignment.is_valid(raise_exception=True)
        proxy_user = assignment.validated_data["user"]
        AdminProxyDesignation.objects.select_for_update().filter(singleton=1).delete()
        designation = AdminProxyDesignation.objects.create(
            singleton=1,
            user=proxy_user,
            delegated_by=actor,
        )
        audit_access_change(
            actor=actor,
            target=proxy_user,
            action="access.admin_proxy_assigned",
            changes={"delegated_by": actor.email},
        )
        return Response({"proxy": self.get_serializer(designation).data})

    @transaction.atomic
    def delete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        actor = self._require_administrator()
        designation = (
            AdminProxyDesignation.objects.select_for_update()
            .select_related("user")
            .filter(singleton=1)
            .first()
        )
        if designation is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        proxy_user = designation.user
        designation.delete()
        audit_access_change(
            actor=actor,
            target=proxy_user,
            action="access.admin_proxy_revoked",
            changes={"revoked_by": actor.email},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserDirectoryView(ListAPIView[User]):
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "users.view"
    serializer_class = UserDirectorySerializer
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("email", "display_name", "first_name", "last_name")
    ordering_fields = ("email", "display_name", "first_name", "last_name")
    ordering = ("display_name", "email")

    def get_queryset(self) -> QuerySet[User]:
        return User.objects.filter(is_active=True)


class BusinessPermissionViewSet(
    mixins.ListModelMixin,
    viewsets.GenericViewSet[BusinessPermission],
):
    serializer_class = BusinessPermissionSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "permissions.manage"
    queryset = BusinessPermission.objects.all()
    pagination_class = None


class RoleViewSet(viewsets.ModelViewSet[Role]):
    serializer_class = RoleSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_required = "roles.manage"
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("name", "description")
    ordering_fields = ("name", "created_at")
    ordering = ("name",)

    def get_queryset(self) -> QuerySet[Role]:
        return Role.objects.prefetch_related("permissions").annotate(
            user_count=Count("user_memberships", distinct=True)
        )

    def perform_create(self, serializer: Any) -> None:
        _require_field_capability(
            request=self.request,
            field_name="permission_keys",
            permission_key="permissions.manage",
        )
        role = serializer.save()
        actor = cast(User, self.request.user)
        audit_access_change(
            actor=actor,
            target=actor,
            action="access.role_created",
            changes={"role_id": str(role.id), "role_name": role.name},
        )

    def perform_update(self, serializer: Any) -> None:
        _require_field_capability(
            request=self.request,
            field_name="permission_keys",
            permission_key="permissions.manage",
        )
        role = serializer.save()
        actor = cast(User, self.request.user)
        audit_access_change(
            actor=actor,
            target=actor,
            action="access.role_updated",
            changes={"role_id": str(role.id), "role_name": role.name},
        )

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        role = self.get_object()
        if role.is_system:
            return Response(
                {"detail": "System roles cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)


class AccessUserViewSet(viewsets.ModelViewSet[User]):
    serializer_class = AccessUserSerializer
    permission_classes = (IsAuthenticated, HasBusinessPermission)
    permission_map: ClassVar[dict[str, str]] = {
        "list": "users.view",
        "retrieve": "users.view",
        "create": "users.manage",
        "update": "users.manage",
        "partial_update": "users.manage",
        "destroy": "users.manage",
    }
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("email", "display_name", "first_name", "last_name")
    ordering_fields = ("email", "display_name", "created_at")
    ordering = ("email",)
    http_method_names = ("get", "post", "patch", "head", "options")

    def get_queryset(self) -> QuerySet[User]:
        return User.objects.prefetch_related(
            "role_memberships__role",
            "permission_overrides__permission",
        )

    def perform_create(self, serializer: Any) -> None:
        self._check_access_assignment_permissions()
        user = serializer.save()
        audit_access_change(
            actor=cast(User, self.request.user),
            target=user,
            action="access.user_created",
            changes={"email": user.email},
        )

    def perform_update(self, serializer: Any) -> None:
        self._check_access_assignment_permissions()
        user = serializer.save()
        audit_access_change(
            actor=cast(User, self.request.user),
            target=user,
            action="access.user_updated",
            changes={
                "roles": list(user.role_memberships.values_list("role__name", flat=True)),
                "overrides": dict(user.permission_overrides.values_list("permission_id", "effect")),
                "is_active": user.is_active,
            },
        )

    def _check_access_assignment_permissions(self) -> None:
        _require_field_capability(
            request=self.request,
            field_name="role_ids",
            permission_key="roles.manage",
        )
        _require_field_capability(
            request=self.request,
            field_name="permission_overrides",
            permission_key="permissions.manage",
        )
