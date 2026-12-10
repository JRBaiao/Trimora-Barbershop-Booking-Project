"""IP-based rate limits for public endpoints.

Rates are looked up on every request (rather than once at import time, as in
DRF's default implementation) so they can be tuned from settings and tests.
Limits apply to every caller, authenticated or not.
"""

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle


class _IPRateThrottle(SimpleRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class PublicRateThrottle(_IPRateThrottle):
    scope = "public"


class AvailabilityRateThrottle(_IPRateThrottle):
    scope = "availability"


class BookingBurstRateThrottle(_IPRateThrottle):
    scope = "booking_burst"


class BookingSustainedRateThrottle(_IPRateThrottle):
    scope = "booking_sustained"


class AccountRateThrottle(_IPRateThrottle):
    """Sign-up, log-in and password-reset requests."""

    scope = "account"
