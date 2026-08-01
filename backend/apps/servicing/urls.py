from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.servicing.views import CalibrationRecordViewSet, MaintenanceRecordViewSet

app_name = "servicing"

router = DefaultRouter()
router.register("calibrations", CalibrationRecordViewSet, basename="calibration")
router.register("maintenance", MaintenanceRecordViewSet, basename="maintenance")

urlpatterns = [path("", include(router.urls))]
