from django.urls import path

from apps.common.views import (
    ApiRootView,
    HealthCheckView,
    ReleaseInfoView,
    ReleaseManagementView,
    ReleaseRollbackView,
)

app_name = "common"

urlpatterns = [
    path("", ApiRootView.as_view(), name="api-root"),
    path("health/", HealthCheckView.as_view(), name="health"),
    path("release/", ReleaseInfoView.as_view(), name="release-info"),
    path("release/manage/", ReleaseManagementView.as_view(), name="release-management"),
    path("release/rollback/", ReleaseRollbackView.as_view(), name="release-rollback"),
]
