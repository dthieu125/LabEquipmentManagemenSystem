from django.urls import path

from apps.common.views import ApiRootView, HealthCheckView

app_name = "common"

urlpatterns = [
    path("", ApiRootView.as_view(), name="api-root"),
    path("health/", HealthCheckView.as_view(), name="health"),
]
