from django.conf import settings
from django.db import connection
from django.urls import reverse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import BusinessSettings
from .serializers import BusinessSettingsSerializer


class PublicAPIMixin:
    """Anonymous, read-mostly endpoints.

    They do not use session authentication, so a staff member who is logged in
    to the admin in the same browser is treated like any other visitor (and the
    JSON-only endpoints are not exposed to CSRF-style form submissions).
    """

    authentication_classes: list = []
    permission_classes = [AllowAny]


class BusinessSettingsView(PublicAPIMixin, APIView):
    def get(self, request):
        settings_obj = BusinessSettings.load()
        return Response(BusinessSettingsSerializer(settings_obj).data)


class HealthCheckView(PublicAPIMixin, APIView):
    throttle_classes: list = []

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok"})


class ApiIndexView(PublicAPIMixin, APIView):
    """Landing page of the API server (/ and /api/v1/): links to the public endpoints."""

    def get(self, request):
        def link(name: str) -> str:
            return request.build_absolute_uri(reverse(name))

        data = {
            "name": "Trimora API",
            "version": "v1",
            "endpoints": {
                "services": link("service-list"),
                "barbers": link("barber-list"),
                "availability": link("availability") + "?service={id}&date=YYYY-MM-DD",
                "appointments": link("appointment-create"),
                "business_settings": link("business-settings"),
                "account": link("account-session"),
                "health": link("health"),
            },
        }
        if settings.DEBUG:
            # Development only: never advertise the admin's (secret) path in production.
            data["development"] = {
                "note": "This is the API server. The website runs separately.",
                "website": "http://localhost:5173",
                "admin": link("admin:index"),
            }
        return Response(data)
