"""Account emails."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from apps.core.models import BusinessSettings

logger = logging.getLogger("trimora.email")


def _duration_label(seconds: int) -> str:
    minutes = max(1, seconds // 60)
    if minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} hour" if hours == 1 else f"{hours} hours"
    return f"{minutes} minutes"


def send_password_reset(user, *, reset_url: str) -> bool:
    """Email a password reset link. Never raises; failures are logged."""
    try:
        business = BusinessSettings.load()
        context = {
            "business": business,
            "first_name": user.first_name or "there",
            "reset_url": reset_url,
            "valid_for": _duration_label(settings.PASSWORD_RESET_TIMEOUT),
        }
        message = EmailMultiAlternatives(
            subject=f"Reset your {business.name} password",
            body=render_to_string("emails/password_reset.txt", context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
            reply_to=[business.email] if business.email else None,
        )
        message.attach_alternative(render_to_string("emails/password_reset.html", context), "text/html")
        message.send(fail_silently=False)
    except Exception as exc:
        logger.error("Password reset email FAILED for account %s: %s", user.pk, exc, exc_info=True)
        return False
    logger.info("Password reset email sent for account %s", user.pk)
    return True
