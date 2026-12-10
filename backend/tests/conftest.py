from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Barber, Service
from apps.core.models import BusinessSettings, OpeningHours
from apps.scheduling.models import Appointment, AppointmentStatus, WorkingHours

TZ = ZoneInfo("Europe/Brussels")

def at(day: date, hhmm: str) -> datetime:
    """Aware datetime for a local Brussels wall-clock time."""
    hours, minutes = (int(part) for part in hhmm.split(":"))
    return datetime.combine(day, time(hours, minutes), tzinfo=TZ)

def next_weekday(weekday: int, min_days: int = 2) -> date:
    """The first given weekday (0 = Monday) at least `min_days` from today."""
    day = timezone.localdate(timezone=TZ) + timedelta(days=min_days)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day

def make_barber(
    name: str,
    services: list[Service],
    *,
    days=range(6),
    start: str = "09:00",
    end: str = "18:00",
    break_: tuple[str, str] | None = ("12:00", "13:00"),
    order: int = 0,
) -> Barber:
    barber = Barber.objects.create(
        full_name=name,
        slug=name.lower().replace(" ", "-"),
        bio=f"{name} is a barber.",
        years_experience=5,
        specialties=["Fades"],
        display_order=order,
    )
    barber.services.set(services)
    for weekday in days:
        WorkingHours.objects.create(
            barber=barber,
            day_of_week=weekday,
            start_time=time.fromisoformat(start),
            end_time=time.fromisoformat(end),
            break_start=time.fromisoformat(break_[0]) if break_ else None,
            break_end=time.fromisoformat(break_[1]) if break_ else None,
        )
    return barber

def make_appointment(barber, service, start: datetime, *, status=AppointmentStatus.CONFIRMED, email="someone@example.com", **extra):
    return Appointment.objects.create(
        customer_name=extra.pop("customer_name", "Existing Customer"),
        customer_email=email,
        customer_phone="+32 470 00 00 00",
        service=service,
        barber=barber,
        start_time=start,
        end_time=start + timedelta(minutes=service.duration_minutes),
        duration_minutes=service.duration_minutes,
        price_at_booking=service.price,
        status=status,
        **extra,
    )

@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()

@pytest.fixture
def api_client() -> APIClient:
    return APIClient()

@pytest.fixture
def business(db) -> BusinessSettings:
    settings_obj = BusinessSettings.load()
    settings_obj.timezone = "Europe/Brussels"
    settings_obj.slot_interval_minutes = 15
    settings_obj.booking_window_days = 60
    settings_obj.min_booking_notice_minutes = 60
    settings_obj.email = "hello@trimora.test"
    settings_obj.phone = "+32 2 123 45 67"
    settings_obj.save()
    for weekday in range(6):
        OpeningHours.objects.update_or_create(
            settings=settings_obj,
            day_of_week=weekday,
            defaults={"is_closed": False, "open_time": time(9), "close_time": time(19)},
        )
    OpeningHours.objects.update_or_create(
        settings=settings_obj, day_of_week=6, defaults={"is_closed": True, "open_time": None, "close_time": None}
    )
    return settings_obj

@pytest.fixture
def haircut(db) -> Service:
    return Service.objects.create(
        name="Classic Haircut",
        slug="classic-haircut",
        description="A timeless cut.",
        price=Decimal("25.00"),
        duration_minutes=30,
        is_featured=True,
        display_order=1,
    )

@pytest.fixture
def beard_trim(db) -> Service:
    return Service.objects.create(
        name="Beard Trim", slug="beard-trim", description="Shape-up.", price=Decimal("15.00"),
        duration_minutes=20, display_order=2,
    )

@pytest.fixture
def premium(db) -> Service:
    return Service.objects.create(
        name="Premium Grooming", slug="premium-grooming", description="The full ritual.",
        price=Decimal("65.00"), duration_minutes=90, display_order=3,
    )

@pytest.fixture
def barber(business, haircut, beard_trim, premium) -> Barber:
    return make_barber("Marco Ferreira", [haircut, beard_trim, premium], order=0)

@pytest.fixture
def second_barber(business, haircut) -> Barber:
    return make_barber("Liam De Smet", [haircut], order=1)

@pytest.fixture
def booking_day() -> date:
    """A Tuesday a few days ahead: inside the booking window, shop open."""
    return next_weekday(1)

@pytest.fixture
def booking_payload(haircut, barber, booking_day) -> dict:
    return {
        "service": haircut.pk,
        "barber": barber.pk,
        "start": at(booking_day, "10:00").isoformat(),
        "customer_name": "Jan Janssens",
        "customer_email": "jan.janssens@example.com",
        "customer_phone": "+32 470 12 34 56",
        "notes": "Short on the sides please.",
        "accept_policy": True,
        "idempotency_key": str(uuid.uuid4()),
    }

@pytest.fixture
def superuser(db):
    return get_user_model().objects.create_superuser("owner", "owner@trimora.test", "a-Strong-passw0rd!")

@pytest.fixture
def admin_client(client, superuser):
    client.force_login(superuser)
    return client
