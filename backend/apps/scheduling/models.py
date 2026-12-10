from __future__ import annotations

import secrets

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Func, Q

from apps.catalog.models import Barber, Service
from apps.core.models import Weekday

REFERENCE_PREFIX = "TRM-"
# No 0/O, 1/I/L to keep references easy to read over the phone.
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REFERENCE_LENGTH = 8


def generate_reference() -> str:
    return REFERENCE_PREFIX + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LENGTH))


class TsTzRange(Func):
    """SQL `tstzrange(start, end, '[)')` used by the overlap exclusion constraint."""

    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class WorkingHours(models.Model):
    """A barber's regular weekly shift, with an optional daily break."""

    barber = models.ForeignKey(Barber, on_delete=models.CASCADE, related_name="working_hours")
    day_of_week = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField("starts at")
    end_time = models.TimeField("ends at")
    break_start = models.TimeField(null=True, blank=True)
    break_end = models.TimeField(null=True, blank=True)
    is_active = models.BooleanField("active", default=True)

    class Meta:
        ordering = ["barber", "day_of_week"]
        verbose_name = "working hours"
        verbose_name_plural = "working hours"
        constraints = [
            models.UniqueConstraint(fields=["barber", "day_of_week"], name="working_hours_unique_day"),
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="working_hours_valid_range"),
            models.CheckConstraint(
                condition=Q(break_start__isnull=True, break_end__isnull=True)
                | Q(
                    break_start__isnull=False,
                    break_end__isnull=False,
                    break_end__gt=F("break_start"),
                    break_start__gte=F("start_time"),
                    break_end__lte=F("end_time"),
                ),
                name="working_hours_valid_break",
            ),
        ]

    def __str__(self) -> str:
        text = f"{self.barber} · {self.get_day_of_week_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M}"
        if self.break_start and self.break_end:
            text += f" (break {self.break_start:%H:%M}–{self.break_end:%H:%M})"
        return text

    def clean(self) -> None:
        errors = {}
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            errors["end_time"] = "The shift must end after it starts."
        if bool(self.break_start) != bool(self.break_end):
            errors["break_end"] = "Set both the start and end of the break, or neither."
        elif self.break_start and self.break_end and self.start_time and self.end_time:
            if self.break_end <= self.break_start:
                errors["break_end"] = "The break must end after it starts."
            elif self.break_start < self.start_time or self.break_end > self.end_time:
                errors["break_start"] = "The break must fall within the working hours."
        if errors:
            raise ValidationError(errors)


class BlockedTimeSlot(models.Model):
    """One-off unavailability: an absence, a break, or a shop-wide holiday."""

    class Kind(models.TextChoices):
        ABSENCE = "ABSENCE", "Absence / leave"
        BREAK = "BREAK", "Break"
        HOLIDAY = "HOLIDAY", "Holiday / closure"
        OTHER = "OTHER", "Other"

    barber = models.ForeignKey(
        Barber,
        on_delete=models.CASCADE,
        related_name="blocked_slots",
        null=True,
        blank=True,
        help_text="Leave empty to block the whole barbershop (e.g. a public holiday).",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.ABSENCE)
    start_time = models.DateTimeField("starts at")
    end_time = models.DateTimeField("ends at")
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_time"]
        verbose_name = "blocked time"
        verbose_name_plural = "blocked times (breaks, holidays, absences)"
        indexes = [models.Index(fields=["start_time", "end_time"], name="blocked_slot_range_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="blocked_slot_valid_range"),
        ]

    def __str__(self) -> str:
        who = self.barber or "Whole barbershop"
        return f"{who}: {self.get_kind_display()} ({self.start_time:%Y-%m-%d %H:%M})"

    def clean(self) -> None:
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "The end must be after the start."})


class AppointmentStatus(models.TextChoices):
    CONFIRMED = "CONFIRMED", "Confirmed"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"
    NO_SHOW = "NO_SHOW", "No-show"


# Appointments in these statuses occupy the barber's chair. Cancelled and
# no-show appointments free the time so it can be rebooked.
BLOCKING_STATUSES = (AppointmentStatus.CONFIRMED, AppointmentStatus.COMPLETED)


class EmailStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SENT = "SENT", "Sent"
    FAILED = "FAILED", "Failed"
    SKIPPED = "SKIPPED", "Not sent"


class BookingSource(models.TextChoices):
    ONLINE = "ONLINE", "Online"
    STAFF = "STAFF", "Staff"


class AppointmentQuerySet(models.QuerySet):
    def blocking(self):
        return self.filter(status__in=BLOCKING_STATUSES)

    def overlapping(self, start, end):
        return self.filter(start_time__lt=end, end_time__gt=start)


class Appointment(models.Model):
    reference = models.CharField(max_length=16, unique=True, editable=False, default=generate_reference)

    customer_name = models.CharField(max_length=120)
    customer_email = models.EmailField(max_length=254, blank=True)
    customer_phone = models.CharField(max_length=32, blank=True)
    customer_notes = models.TextField(max_length=500, blank=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_appointments",
        verbose_name="customer account",
        help_text="Set when the customer was logged in to their account while booking online.",
    )

    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="appointments")
    barber = models.ForeignKey(Barber, on_delete=models.PROTECT, related_name="appointments")
    start_time = models.DateTimeField("starts at")
    end_time = models.DateTimeField("ends at")
    # Preserved at booking time: later price/duration changes do not alter
    # existing appointments.
    duration_minutes = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    price_at_booking = models.DecimalField("price (€)", max_digits=7, decimal_places=2)

    status = models.CharField(
        max_length=10, choices=AppointmentStatus.choices, default=AppointmentStatus.CONFIRMED
    )
    source = models.CharField(max_length=6, choices=BookingSource.choices, default=BookingSource.ONLINE)
    policy_accepted_at = models.DateTimeField(
        null=True, blank=True, help_text="When the customer accepted the privacy notice and booking policy."
    )
    idempotency_key = models.UUIDField(null=True, blank=True, unique=True, editable=False)

    confirmation_email_status = models.CharField(
        "confirmation email", max_length=8, choices=EmailStatus.choices, default=EmailStatus.PENDING
    )
    confirmation_email_sent_at = models.DateTimeField(null=True, blank=True)
    confirmation_email_error = models.CharField(max_length=500, blank=True)

    cancelled_at = models.DateTimeField(null=True, blank=True)
    anonymized_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AppointmentQuerySet.as_manager()

    class Meta:
        ordering = ["-start_time"]
        indexes = [
            models.Index(fields=["barber", "start_time"], name="appointment_barber_start_idx"),
            models.Index(fields=["status", "start_time"], name="appointment_status_start_idx"),
            models.Index(fields=["customer_email"], name="appointment_customer_email_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F("start_time")), name="appointment_valid_range"),
            models.CheckConstraint(condition=Q(price_at_booking__gte=0), name="appointment_price_non_negative"),
            # The final guarantee against double bookings: PostgreSQL refuses
            # any two active appointments for the same barber whose
            # [start, end) ranges overlap, whatever code path inserts them.
            ExclusionConstraint(
                name="appointment_no_overlap_per_barber",
                expressions=[
                    (TsTzRange("start_time", "end_time", RangeBoundary()), RangeOperators.OVERLAPS),
                    ("barber", RangeOperators.EQUAL),
                ],
                condition=Q(status__in=BLOCKING_STATUSES),
                violation_error_message="This barber already has an appointment at this time.",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · {self.customer_name}"

    @property
    def is_blocking(self) -> bool:
        return self.status in BLOCKING_STATUSES
