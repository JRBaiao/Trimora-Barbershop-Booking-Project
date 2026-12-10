"""Branded admin site with brute-force protection on the login form."""

from __future__ import annotations

import hashlib
import logging

from django.conf import settings
from django.contrib import admin
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse

from .utils import get_client_ip

logger = logging.getLogger("trimora.security")


class TrimoraAdminSite(admin.AdminSite):
    site_header = "Trimora"
    site_title = "Trimora administration"
    index_title = "Barbershop management"
    enable_nav_sidebar = True

    @staticmethod
    def _attempts_key(request) -> str:
        ip = get_client_ip(request)
        digest = hashlib.sha256(ip.encode()).hexdigest()[:32]
        return f"admin-login-failures:{digest}"

    def index(self, request, extra_context=None):
        # A barber's own account has one thing to look at: their schedule.
        from apps.scheduling.staff import own_schedule_only

        if own_schedule_only(request.user):
            return HttpResponseRedirect(
                reverse("admin:scheduling_appointment_my_schedule", current_app=self.name)
            )
        return super().index(request, extra_context)

    def login(self, request, extra_context=None):
        key = self._attempts_key(request)
        max_attempts = settings.ADMIN_LOGIN_MAX_ATTEMPTS
        lockout = settings.ADMIN_LOGIN_LOCKOUT_SECONDS
        failures = cache.get(key, 0)

        if request.method == "POST" and failures >= max_attempts:
            logger.warning("Admin login blocked after repeated failures from %s", get_client_ip(request))
            context = {
                **self.each_context(request),
                "title": "Too many attempts",
                "lockout_minutes": max(1, lockout // 60),
            }
            return TemplateResponse(request, "admin/login_locked.html", context, status=429)

        response = super().login(request, extra_context)

        if request.method == "POST":
            if request.user.is_authenticated and request.user.is_staff:
                cache.delete(key)
            elif response.status_code == 200:  # the form was re-displayed with errors
                cache.set(key, failures + 1, timeout=lockout)
        return response
