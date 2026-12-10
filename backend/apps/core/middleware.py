from django.conf import settings
from django.utils import timezone


class BusinessTimezoneMiddleware:
    """Render and parse admin datetimes in the barbershop's own timezone.

    Timestamps are stored in UTC. Staff always think in local shop time, so the
    timezone configured in Business settings is activated for admin requests.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_prefix = "/" + settings.ADMIN_URL

    def __call__(self, request):
        if request.path.startswith(self.admin_prefix):
            from .models import BusinessSettings

            try:
                timezone.activate(BusinessSettings.load().tzinfo)
            except Exception:  # pragma: no cover - fall back to settings.TIME_ZONE
                timezone.deactivate()
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()
