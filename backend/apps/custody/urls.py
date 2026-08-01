from rest_framework.routers import DefaultRouter

from apps.custody.views import BorrowTransactionViewSet, EquipmentMovementViewSet

app_name = "custody"

router = DefaultRouter()
router.register("transactions", BorrowTransactionViewSet, basename="transaction")
router.register("movements", EquipmentMovementViewSet, basename="movement")

urlpatterns = router.urls
