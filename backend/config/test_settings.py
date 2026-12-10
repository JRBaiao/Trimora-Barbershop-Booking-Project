"""Settings used by the automated test-suite."""

import tempfile

from .settings import *  # noqa: F401,F403
from .settings import REST_FRAMEWORK

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "Trimora <bookings@trimora.test>"
RESEND_API_KEY = ""

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MEDIA_ROOT = tempfile.mkdtemp(prefix="trimora-test-media-")

# Generous limits so ordinary tests are never throttled; throttling has its
# own dedicated tests that lower these values.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        "public": "10000/min",
        "availability": "10000/min",
        "booking_burst": "10000/min",
        "booking_sustained": "10000/hour",
        "account": "10000/min",
    },
}
