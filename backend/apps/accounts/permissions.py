from typing import Any, cast

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.services import has_capability


class HasBusinessPermission(BasePermission):
    message = "You do not have permission to perform this action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = cast(User, request.user)
        if not user.is_authenticated or not user.is_active:
            return False
        permission_map: dict[str, str] = getattr(view, "permission_map", {})
        action = getattr(view, "action", (request.method or "").lower())
        permission_key: str | None = permission_map.get(action)
        if permission_key is None:
            permission_key = getattr(view, "permission_required", None)
        return permission_key is None or has_capability(user, permission_key)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        return self.has_permission(request, view)
