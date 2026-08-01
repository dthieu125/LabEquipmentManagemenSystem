from rest_framework.routers import DefaultRouter

from apps.inventory.views import (
    CustomFieldDefinitionViewSet,
    EquipmentCategoryViewSet,
    EquipmentViewSet,
    LocationViewSet,
)

app_name = "inventory"

router = DefaultRouter()
router.register("categories", EquipmentCategoryViewSet, basename="category")
router.register("locations", LocationViewSet, basename="location")
router.register("custom-fields", CustomFieldDefinitionViewSet, basename="custom-field")
router.register("equipment", EquipmentViewSet, basename="equipment")

urlpatterns = router.urls
