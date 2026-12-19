from rest_framework.routers import SimpleRouter

from .views import DetectionSettingsViewSet, ShiftTemplateViewSet

router = SimpleRouter()
router.register("settings/shift-templates", ShiftTemplateViewSet, basename="shift-template")
router.register("settings/detection", DetectionSettingsViewSet, basename="detection-settings")
urlpatterns = router.urls
