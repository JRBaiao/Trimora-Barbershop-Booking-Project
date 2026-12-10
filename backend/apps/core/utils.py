from django.http import HttpRequest
from rest_framework.settings import api_settings


def get_client_ip(request: HttpRequest) -> str:
    """Return the client IP, trusting X-Forwarded-For only for known proxies.

    Mirrors Django REST Framework's logic so the admin login limiter and the API
    throttles identify clients the same way.
    """
    remote_addr = request.META.get("REMOTE_ADDR", "")
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    num_proxies = api_settings.NUM_PROXIES or 0
    if not forwarded or num_proxies <= 0:
        return remote_addr
    addresses = [part.strip() for part in forwarded.split(",") if part.strip()]
    if not addresses:
        return remote_addr
    return addresses[-min(num_proxies, len(addresses))]
