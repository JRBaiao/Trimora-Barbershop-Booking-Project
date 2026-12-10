"""GDPR retention for customer accounts."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core.models import BusinessSettings
from apps.scheduling.models import Appointment, AppointmentStatus


def inactive_customer_accounts(*, now: datetime | None = None) -> QuerySet:
    """Customer accounts not used for the whole retention period.

    "Used" means logged in (or signed up, if never logged in since). Accounts
    with an upcoming appointment are kept. Staff accounts are never included.
    """
    now = now or timezone.now()
    cutoff = now - timedelta(days=BusinessSettings.load().data_retention_days)
    upcoming = Appointment.objects.filter(
        status=AppointmentStatus.CONFIRMED, end_time__gt=now, customer__isnull=False
    ).values("customer_id")
    return (
        get_user_model()
        .objects.filter(customer_profile__isnull=False, is_staff=False, is_superuser=False)
        .filter(Q(last_login__lt=cutoff) | Q(last_login__isnull=True, date_joined__lt=cutoff))
        .exclude(pk__in=upcoming)
    )
