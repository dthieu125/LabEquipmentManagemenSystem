from rest_framework.routers import DefaultRouter

from apps.data_exchange.views import ExportJobViewSet, ImportJobViewSet

app_name = "data_exchange"

router = DefaultRouter()
router.register("imports", ImportJobViewSet, basename="import-job")
router.register("exports", ExportJobViewSet, basename="export-job")

urlpatterns = router.urls
