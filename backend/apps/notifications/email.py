"""Customer notifications."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.core.models import BusinessSettings
from apps.scheduling.models import Appointment, EmailStatus

logger = logging.getLogger("trimora.email")


def _format_price(amount) -> str:
    return f"€{amount:,.2f}".replace(",", " ")


def build_confirmation_context(appointment: Appointment, *, is_update: bool = False) -> dict:
    business = BusinessSettings.load()
    tz = business.tzinfo
    start = appointment.start_time.astimezone(tz)
    end = appointment.end_time.astimezone(tz)
    return {
        "appointment": appointment,
        "business": business,
        "is_update": is_update,
        "customer_first_name": appointment.customer_name.split(" ")[0],
        "date_label": f"{start:%A} {start.day} {start:%B %Y}",
        "time_label": f"{start:%H:%M} – {end:%H:%M}",
        "price_label": _format_price(appointment.price_at_booking),
        "timezone_label": tz.key.replace("_", " "),
    }


def send_booking_confirmation(appointment_id: int, *, is_update: bool = False) -> bool:
    """Send (or resend) the confirmation email.

    Never raises: a delivery failure must not undo a booking that has already
    been committed. Failures are logged on `trimora.email` and recorded on the
    appointment so staff can see them in the admin and follow up.
    """
    appointment = Appointment.objects.select_related("service", "barber").filter(pk=appointment_id).first()
    if appointment is None:
        logger.error("Confirmation email skipped: appointment %s no longer exists", appointment_id)
        return False
    if not appointment.customer_email:
        Appointment.objects.filter(pk=appointment.pk).update(confirmation_email_status=EmailStatus.SKIPPED)
        return False

    try:
        context = build_confirmation_context(appointment, is_update=is_update)
        business = context["business"]
        verb = "updated" if is_update else "confirmed"
        subject = f"Your {business.name} appointment is {verb} · {appointment.reference}"
        message = EmailMultiAlternatives(
            subject=subject,
            body=render_to_string("emails/booking_confirmation.txt", context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[appointment.customer_email],
            reply_to=[business.email] if business.email else None,
            headers={"X-Entity-Ref-ID": f"{appointment.reference}-{int(appointment.updated_at.timestamp())}"},
        )
        message.attach_alternative(render_to_string("emails/booking_confirmation.html", context), "text/html")
        message.send(fail_silently=False)
    except Exception as exc:
        logger.error(
            "Confirmation email FAILED for appointment %s: %s", appointment.reference, exc, exc_info=True
        )
        Appointment.objects.filter(pk=appointment.pk).update(
            confirmation_email_status=EmailStatus.FAILED,
            confirmation_email_error=str(exc)[:500],
        )
        return False

    Appointment.objects.filter(pk=appointment.pk).update(
        confirmation_email_status=EmailStatus.SENT,
        confirmation_email_sent_at=timezone.now(),
        confirmation_email_error="",
    )
    logger.info("Confirmation email sent for appointment %s", appointment.reference)
    return True
