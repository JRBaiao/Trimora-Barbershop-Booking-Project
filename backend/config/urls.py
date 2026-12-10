from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.core.views import ApiIndexView, HealthCheckView

urlpatterns = [
    path("", ApiIndexView.as_view(), name="api-index"),
    path("api/health/", HealthCheckView.as_view(), name="health"),
    path("api/v1/", ApiIndexView.as_view(), name="api-v1-index"),
    path("api/v1/", include("config.api_urls")),
    path(settings.ADMIN_URL, admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
