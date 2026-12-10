"""GDPR helpers: data minimisation and retention."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.db.models import QuerySet
from django.utils import timezone

from apps.core.models import BusinessSettings

from .models import Appointment

ANONYMISED_NAME = "Anonymised customer"


def anonymize_appointments(queryset: QuerySet[Appointment], *, now: datetime | None = None) -> int:
    """Erase personal data while keeping the appointment for business records."""
    return queryset.filter(anonymized_at__isnull=True).update(
        customer_name=ANONYMISED_NAME,
        customer_email="",
        customer_phone="",
        customer_notes="",
        customer=None,
        confirmation_email_error="",
        idempotency_key=None,
        anonymized_at=now or timezone.now(),
    )


def appointments_past_retention(*, now: datetime | None = None) -> QuerySet[Appointment]:
    now = now or timezone.now()
    retention_days = BusinessSettings.load().data_retention_days
    cutoff = now - timedelta(days=retention_days)
    return Appointment.objects.filter(end_time__lt=cutoff, anonymized_at__isnull=True)
