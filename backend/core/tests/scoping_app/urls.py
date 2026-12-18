from rest_framework.routers import SimpleRouter

from .views import WidgetViewSet

router = SimpleRouter()
router.register("widgets", WidgetViewSet)
urlpatterns = router.urls
