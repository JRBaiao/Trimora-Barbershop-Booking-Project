"""Public REST API, version 1."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.catalog.views import BarberViewSet, ServiceViewSet
from apps.core.views import BusinessSettingsView
from apps.scheduling.views import AppointmentCreateView, AvailabilityView

router = SimpleRouter()
router.register("services", ServiceViewSet, basename="service")
router.register("barbers", BarberViewSet, basename="barber")

urlpatterns = [
    path("availability/", AvailabilityView.as_view(), name="availability"),
    path("appointments/", AppointmentCreateView.as_view(), name="appointment-create"),
    path("business/settings/", BusinessSettingsView.as_view(), name="business-settings"),
    path("account/", include("apps.accounts.urls")),
    *router.urls,
]
