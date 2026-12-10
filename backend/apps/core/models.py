from __future__ import annotations

import zoneinfo
from datetime import time

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from .validators import validate_timezone_name

DEFAULT_CANCELLATION_POLICY = (
    "Need to cancel or reschedule? Please let us know at least 24 hours before your "
    "appointment by phone or by replying to your confirmation email, quoting your "
    "booking reference. Arriving more than 10 minutes late may mean we need to shorten "
    "or reschedule your service. Repeated no-shows may require a deposit for future bookings."
)


class Weekday(models.IntegerChoices):
    MONDAY = 0, "Monday"
    TUESDAY = 1, "Tuesday"
    WEDNESDAY = 2, "Wednesday"
    THURSDAY = 3, "Thursday"
    FRIDAY = 4, "Friday"
    SATURDAY = 5, "Saturday"
    SUNDAY = 6, "Sunday"


class BusinessSettings(models.Model):
    """Singleton holding the barbershop's public details and booking rules."""

    SINGLETON_PK = 1

    name = models.CharField(max_length=120, default="Trimora")
    tagline = models.CharField(max_length=200, blank=True, default="Precision grooming in the heart of Brussels")
    address_line = models.CharField("street address", max_length=200)
    postal_code = models.CharField(max_length=20)
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="Belgium")
    maps_url = models.URLField("map link", blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40)
    timezone = models.CharField(
        max_length=64,
        default="Europe/Brussels",
        validators=[validate_timezone_name],
        help_text="IANA timezone used to interpret opening hours and display appointments.",
    )

    instagram_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    tiktok_url = models.URLField(blank=True)

    cancellation_policy = models.TextField(default=DEFAULT_CANCELLATION_POLICY)

    # Booking rules
    slot_interval_minutes = models.PositiveSmallIntegerField(
        default=15,
        validators=[MinValueValidator(5), MaxValueValidator(60)],
        help_text="Spacing between bookable start times shown to customers.",
    )
    booking_window_days = models.PositiveSmallIntegerField(
        default=60,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        help_text="How many days ahead customers can book online.",
    )
    min_booking_notice_minutes = models.PositiveIntegerField(
        default=60,
        validators=[MaxValueValidator(7 * 24 * 60)],
        help_text="Minimum time between booking online and the appointment start.",
    )
    cancellation_notice_hours = models.PositiveSmallIntegerField(default=24)
    data_retention_days = models.PositiveIntegerField(
        default=730,
        validators=[MinValueValidator(30)],
        help_text="Customer details are anonymised this many days after an appointment.",
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "business settings"
        verbose_name_plural = "business settings"

    def __str__(self) -> str:
        return f"{self.name} settings"

    def save(self, *args, **kwargs) -> None:
        self.pk = self.SINGLETON_PK
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # pragma: no cover - guarded in admin too
        raise ValidationError("Business settings cannot be deleted.")

    @classmethod
    def load(cls) -> "BusinessSettings":
        obj = cls.objects.filter(pk=cls.SINGLETON_PK).first()
        if obj is None:
            obj, _ = cls.objects.get_or_create(
                pk=cls.SINGLETON_PK,
                defaults={
                    "address_line": "Rue de Flandre 42",
                    "postal_code": "1000",
                    "city": "Brussels",
                    "email": "hello@trimora.example",
                    "phone": "+32 2 123 45 67",
                },
            )
        return obj

    @property
    def tzinfo(self) -> zoneinfo.ZoneInfo:
        return zoneinfo.ZoneInfo(self.timezone)

    @property
    def full_address(self) -> str:
        return f"{self.address_line}, {self.postal_code} {self.city}, {self.country}"

    def opening_hours_for(self, weekday: int) -> "OpeningHours | None":
        for entry in self.opening_hours.all():
            if entry.day_of_week == weekday:
                return None if entry.is_closed else entry
        return None


class OpeningHours(models.Model):
    """Barbershop opening hours for one day of the week."""

    settings = models.ForeignKey(BusinessSettings, on_delete=models.CASCADE, related_name="opening_hours")
    day_of_week = models.PositiveSmallIntegerField(choices=Weekday.choices)
    is_closed = models.BooleanField(default=False)
    open_time = models.TimeField(null=True, blank=True)
    close_time = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["day_of_week"]
        verbose_name = "opening hours"
        verbose_name_plural = "opening hours"
        constraints = [
            models.UniqueConstraint(fields=["settings", "day_of_week"], name="opening_hours_unique_day"),
            models.CheckConstraint(
                condition=Q(is_closed=True)
                | Q(open_time__isnull=False, close_time__isnull=False, close_time__gt=F("open_time")),
                name="opening_hours_valid_range",
            ),
        ]

    def __str__(self) -> str:
        label = self.get_day_of_week_display()
        if self.is_closed:
            return f"{label}: closed"
        return f"{label}: {self.open_time:%H:%M}–{self.close_time:%H:%M}"

    def clean(self) -> None:
        if self.is_closed:
            return
        if self.open_time is None or self.close_time is None:
            raise ValidationError("Set both opening and closing times, or mark the day as closed.")
        if self.close_time <= self.open_time:
            raise ValidationError({"close_time": "Closing time must be after opening time."})


DEFAULT_OPENING_HOURS: dict[int, tuple[time, time] | None] = {
    Weekday.MONDAY: (time(10, 0), time(18, 0)),
    Weekday.TUESDAY: (time(9, 0), time(19, 0)),
    Weekday.WEDNESDAY: (time(9, 0), time(19, 0)),
    Weekday.THURSDAY: (time(9, 0), time(20, 0)),
    Weekday.FRIDAY: (time(9, 0), time(20, 0)),
    Weekday.SATURDAY: (time(9, 0), time(17, 0)),
    Weekday.SUNDAY: None,
}
