"""Session login for customers on the public API."""

from __future__ import annotations

from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication

from apps.core.exceptions import CsrfFailed

from .models import is_customer


class CustomerSessionAuthentication(SessionAuthentication):
    """Recognises a signed-in customer from the session cookie.

    Any other session, such as a staff member signed in to the admin in the
    same browser, is ignored: the request is handled as anonymous, exactly as
    before customer accounts existed. As with DRF's SessionAuthentication, the
    CSRF token is checked on every unsafe request from a signed-in customer.
    """

    def authenticate(self, request):
        user = getattr(request._request, "user", None)
        if not is_customer(user):
            return None
        self.enforce_csrf(request)
        return (user, None)

    def enforce_csrf(self, request):
        try:
            super().enforce_csrf(request)
        except exceptions.PermissionDenied as exc:
            raise CsrfFailed() from exc


def enforce_csrf(request) -> None:
    """Check the CSRF token even when nobody is signed in (no-op for GET)."""
    CustomerSessionAuthentication().enforce_csrf(request)
