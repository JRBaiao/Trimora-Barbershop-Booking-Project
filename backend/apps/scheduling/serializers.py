from __future__ import annotations

from datetime import date, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from apps.catalog.models import Barber, Service
from apps.core.models import BusinessSettings
from apps.core.validators import clean_free_text, validate_person_name, validate_phone_number

from .availability import Slot
from .models import Appointment


class AvailabilityQuerySerializer(serializers.Serializer):
    service = serializers.PrimaryKeyRelatedField(
        queryset=Service.objects.active(),
        error_messages={"does_not_exist": "This service is not available."},
    )
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    barber = serializers.PrimaryKeyRelatedField(
        queryset=Barber.objects.active(),
        required=False,
        allow_null=True,
        error_messages={"does_not_exist": "This barber is not available."},
    )

    def validate_date(self, value: date) -> date:
        business = BusinessSettings.load()
        today = timezone.now().astimezone(business.tzinfo).date()
        if value < today:
            raise serializers.ValidationError("Please choose today or a future date.")
        if value > today + timedelta(days=business.booking_window_days):
            raise serializers.ValidationError(
                f"Appointments can be booked up to {business.booking_window_days} days in advance."
            )
        return value

    def validate(self, attrs):
        barber = self.context.get("barber") or attrs.get("barber")
        if barber is not None and not barber.services.filter(pk=attrs["service"].pk).exists():
            raise serializers.ValidationError({"barber": ["This barber does not offer the selected service."]})
        attrs["barber"] = barber
        return attrs


def availability_payload(
    *, service: Service, day: date, barber: Barber | None, slots: list[Slot], business: BusinessSettings | None = None
) -> dict:
    tz = (business or BusinessSettings.load()).tzinfo
    return {
        "date": day.isoformat(),
        "timezone": tz.key,
        "service": {
            "id": service.pk,
            "name": service.name,
            "duration_minutes": service.duration_minutes,
            "price": f"{service.price:.2f}",
        },
        "barber": barber.pk if barber else None,
        "slots": [
            {
                "start": slot.start.astimezone(tz).isoformat(),
                "end": slot.end.astimezone(tz).isoformat(),
                "time": slot.start.astimezone(tz).strftime("%H:%M"),
                "barber_ids": list(slot.barber_ids),
            }
            for slot in slots
        ],
    }


def _django_to_drf(func, value):
    try:
        return func(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc


class AppointmentCreateSerializer(serializers.Serializer):
    service = serializers.IntegerField(min_value=1)
    barber = serializers.IntegerField(min_value=1, required=False, allow_null=True, default=None)
    start = serializers.DateTimeField()
    customer_name = serializers.CharField(max_length=120)
    customer_email = serializers.EmailField(max_length=254)
    customer_phone = serializers.CharField(max_length=32)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    accept_policy = serializers.BooleanField()
    idempotency_key = serializers.UUIDField(required=False, allow_null=True, default=None)
    # Honeypot: hidden from humans in the booking form, often filled by bots.
    website = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)

    def validate_customer_name(self, value: str) -> str:
        return _django_to_drf(validate_person_name, value)

    def validate_customer_email(self, value: str) -> str:
        return value.strip()

    def validate_customer_phone(self, value: str) -> str:
        return _django_to_drf(validate_phone_number, value)

    def validate_notes(self, value: str) -> str:
        return clean_free_text(value)

    def validate_accept_policy(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("Please accept the privacy notice and booking policy.")
        return value

    def validate(self, attrs):
        if attrs.get("website"):
            raise serializers.ValidationError("We could not process this booking.")
        return attrs


class AppointmentConfirmationSerializer(serializers.ModelSerializer):
    """What the customer sees after booking: only their own appointment."""

    service = serializers.SerializerMethodField()
    barber = serializers.SerializerMethodField()
    start = serializers.SerializerMethodField()
    end = serializers.SerializerMethodField()
    price = serializers.DecimalField(source="price_at_booking", max_digits=7, decimal_places=2)
    currency = serializers.SerializerMethodField()
    timezone = serializers.SerializerMethodField()
    customer = serializers.SerializerMethodField()
    notes = serializers.CharField(source="customer_notes")

    class Meta:
        model = Appointment
        fields = [
            "reference",
            "status",
            "service",
            "barber",
            "start",
            "end",
            "timezone",
            "duration_minutes",
            "price",
            "currency",
            "customer",
            "notes",
        ]

    def _tz(self):
        if "tz" not in self.context:
            self.context["tz"] = BusinessSettings.load().tzinfo
        return self.context["tz"]

    def get_service(self, obj: Appointment):
        return {"id": obj.service_id, "name": obj.service.name}

    def get_barber(self, obj: Appointment):
        return {"id": obj.barber_id, "full_name": obj.barber.full_name, "title": obj.barber.title}

    def get_start(self, obj: Appointment) -> str:
        return obj.start_time.astimezone(self._tz()).isoformat()

    def get_end(self, obj: Appointment) -> str:
        return obj.end_time.astimezone(self._tz()).isoformat()

    def get_timezone(self, obj) -> str:
        return self._tz().key

    def get_currency(self, obj) -> str:
        return "EUR"

    def get_customer(self, obj: Appointment):
        return {"name": obj.customer_name, "email": obj.customer_email, "phone": obj.customer_phone}
