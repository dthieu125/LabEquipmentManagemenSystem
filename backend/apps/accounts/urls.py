from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AccessUserViewSet,
    AdminProxyView,
    BusinessPermissionViewSet,
    CurrentUserView,
    RegistrationView,
    RoleViewSet,
    UserDirectoryView,
)

app_name = "accounts"

router = DefaultRouter()
router.register("permissions", BusinessPermissionViewSet, basename="business-permission")
router.register("roles", RoleViewSet, basename="role")
router.register("access-users", AccessUserViewSet, basename="access-user")

urlpatterns = [
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("register/", RegistrationView.as_view(), name="register"),
    path("admin-proxy/", AdminProxyView.as_view(), name="admin-proxy"),
    path("users/", UserDirectoryView.as_view(), name="user-directory"),
    path("", include(router.urls)),
]
