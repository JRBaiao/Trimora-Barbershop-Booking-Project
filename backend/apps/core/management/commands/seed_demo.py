"""Populate the database with realistic demonstration data.

    python manage.py seed_demo            # only if the database has no services yet
    python manage.py seed_demo --reset    # wipe catalog/schedule data and reseed
    python manage.py seed_demo --no-images

With DEBUG on (local development only), each demo barber also gets a staff
login that shows just their own schedule: username = first name in lower case
(marco, liam, yasmine, noah), password DEMO_BARBER_PASSWORD. These are linked
on every run, also when the catalog already exists, so an existing development
database picks them up on the next start.

Likewise, a demo customer account (DEMO_CUSTOMER_EMAIL, same password) is
created with a few appointments already in it, to try "My account" on the
website.
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.catalog.models import Barber, Service
from apps.core.models import DEFAULT_OPENING_HOURS, BusinessSettings, OpeningHours
from apps.core.signals import BARBER_GROUP
from apps.scheduling.availability import get_available_slots, local_to_utc
from apps.scheduling.models import (
    Appointment,
    AppointmentStatus,
    BlockedTimeSlot,
    BookingSource,
    EmailStatus,
    WorkingHours,
)

SEED_MEDIA = Path(settings.BASE_DIR) / "seed_media"
# Development only: never created unless DEBUG is on.
DEMO_BARBER_PASSWORD = "trimora-dev-password"
DEMO_CUSTOMER_EMAIL = "customer@trimora.example"
DEMO_CUSTOMER = {"first_name": "Jan", "last_name": "Peeters", "phone": "+32 470 12 34 56"}

SERVICES = [
    {
        "name": "Classic Haircut",
        "slug": "classic-haircut",
        "price": "25.00",
        "duration": 30,
        "featured": True,
        "description": (
            "A timeless cut tailored to your head shape, hair type and lifestyle. Includes a "
            "consultation, precision scissor and clipper work, a hot-towel neck finish and styling."
        ),
    },
    {
        "name": "Skin Fade",
        "slug": "skin-fade",
        "price": "30.00",
        "duration": 45,
        "featured": True,
        "description": (
            "A seamless fade blended down to the skin, finished with a razor-sharp line-up and "
            "texture on top. Clean, modern and built to grow out well."
        ),
    },
    {
        "name": "Beard Trim",
        "slug": "beard-trim",
        "price": "15.00",
        "duration": 20,
        "featured": False,
        "description": (
            "Shape, sculpt and line-up with clippers, scissors and a straight-razor edge, "
            "finished with a nourishing beard oil."
        ),
    },
    {
        "name": "Haircut and Beard",
        "slug": "haircut-and-beard",
        "price": "40.00",
        "duration": 60,
        "featured": True,
        "description": (
            "Our signature combination: a full haircut paired with a detailed beard shape-up, "
            "hot towel and straight-razor finish."
        ),
    },
    {
        "name": "Premium Grooming",
        "slug": "premium-grooming",
        "price": "65.00",
        "duration": 90,
        "featured": True,
        "description": (
            "The full Trimora ritual: haircut, traditional hot-towel shave or beard sculpt, "
            "cleansing face treatment and scalp massage, with a drink of your choice."
        ),
    },
]

# Working hours: (start, end, break_start, break_end) by weekday (0 = Monday).
BARBERS = [
    {
        "full_name": "Marco Ferreira",
        "slug": "marco-ferreira",
        "title": "Master Barber & Founder",
        "years": 16,
        "specialties": ["Classic scissor cuts", "Hot-towel shaves", "Beard sculpting"],
        "services": ["classic-haircut", "skin-fade", "beard-trim", "haircut-and-beard", "premium-grooming"],
        "bio": (
            "Marco learned the trade in Lisbon and sharpened it in London's Mayfair before opening "
            "Trimora. He believes a great cut starts with listening, and finishes every appointment "
            "with the same hot-towel ritual he was taught on his first day behind the chair."
        ),
        "hours": {
            1: ("09:00", "18:00", "13:00", "14:00"),
            2: ("09:00", "18:00", "13:00", "14:00"),
            3: ("09:00", "18:00", "13:00", "14:00"),
            4: ("09:00", "18:00", "13:00", "14:00"),
            5: ("09:00", "17:00", "12:30", "13:00"),
        },
    },
    {
        "full_name": "Liam De Smet",
        "slug": "liam-de-smet",
        "title": "Senior Barber",
        "years": 9,
        "specialties": ["Skin fades", "Textured crops", "Sharp line-ups"],
        "services": ["classic-haircut", "skin-fade", "beard-trim", "haircut-and-beard"],
        "bio": (
            "Born and raised in Ghent, Liam is our fade specialist. Expect obsessive blending, "
            "crisp edges and honest advice on what will suit you, and what will still look good "
            "three weeks from now."
        ),
        "hours": {
            0: ("10:00", "18:00", "13:00", "13:45"),
            1: ("11:00", "20:00", "15:00", "15:30"),
            2: ("11:00", "20:00", "15:00", "15:30"),
            3: ("11:00", "20:00", "15:00", "15:30"),
            4: ("11:00", "20:00", "15:00", "15:30"),
        },
    },
    {
        "full_name": "Yasmine El Amrani",
        "slug": "yasmine-el-amrani",
        "title": "Barber & Stylist",
        "years": 7,
        "specialties": ["Curly & textured hair", "Scissor-over-comb", "Beard design"],
        "services": ["classic-haircut", "beard-trim", "haircut-and-beard", "premium-grooming"],
        "bio": (
            "Yasmine trained as a stylist in Brussels before falling for barbering. She is the "
            "person to see for curls, waves and longer styles, and her beard designs are some of "
            "the most requested in the shop."
        ),
        "hours": {
            0: ("10:00", "18:00", "13:00", "13:30"),
            2: ("09:00", "17:00", "12:30", "13:15"),
            3: ("09:00", "17:00", "12:30", "13:15"),
            4: ("09:00", "17:00", "12:30", "13:15"),
            5: ("09:00", "17:00", "12:30", "13:00"),
        },
    },
    {
        "full_name": "Noah Peeters",
        "slug": "noah-peeters",
        "title": "Barber",
        "years": 4,
        "specialties": ["Modern fades", "Crew cuts", "Quick beard tidy-ups"],
        "services": ["classic-haircut", "skin-fade", "beard-trim"],
        "bio": (
            "Noah joined Trimora as an apprentice and quickly became a regular favourite. Fast, "
            "precise and always up to date with what is trending, he is ideal for a sharp cut "
            "on a lunch break."
        ),
        "hours": {
            1: ("10:00", "19:00", "14:00", "14:30"),
            2: ("10:00", "19:00", "14:00", "14:30"),
            3: ("10:00", "19:00", "14:00", "14:30"),
            4: ("10:00", "19:00", "14:00", "14:30"),
            5: ("09:00", "17:00", "13:00", "13:30"),
        },
    },
]

FIRST_NAMES = [
    "Thomas", "Lucas", "Arthur", "Louis", "Noah", "Adam", "Victor", "Jules", "Elias", "Milan",
    "Mohamed", "Hugo", "Finn", "Lars", "Matteo", "Rayan", "Sam", "Daan", "Wout", "Jonas",
]
LAST_NAMES = [
    "Janssens", "Maes", "Jacobs", "Mertens", "Willems", "Claes", "Goossens", "Wouters", "Dubois",
    "Lambert", "Dupont", "Martin", "Leroy", "Benali", "Vermeulen", "Hermans", "Smets", "Aerts",
]


def _t(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


class Command(BaseCommand):
    help = "Seed realistic demo data: services, barbers, schedules, blocked time and appointments."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo data first.")
        parser.add_argument("--no-images", action="store_true", help="Do not attach photos.")
        parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible data.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            Appointment.objects.all().delete()
            BlockedTimeSlot.objects.all().delete()
            WorkingHours.objects.all().delete()
            Barber.objects.all().delete()
            Service.objects.all().delete()
            self.stdout.write("Existing catalog and schedule data deleted.")
        elif Service.objects.exists():
            self.stdout.write("Services already exist; skipping demo seed (use --reset to reseed).")
            self._seed_barber_logins()
            self._seed_demo_customer()
            return

        rng = random.Random(options["seed"])
        with_images = not options["no_images"]

        business = self._seed_business()
        services = self._seed_services(with_images)
        barbers = self._seed_barbers(services, with_images)
        self._seed_blocked_time(business, barbers)
        future, past = self._seed_appointments(business, services, barbers, rng)
        self._seed_barber_logins()
        self._seed_demo_customer()

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(services)} services, {len(barbers)} barbers, "
                f"{future} upcoming and {past} past appointments."
            )
        )

    # ------------------------------------------------------------------ steps
    def _seed_business(self) -> BusinessSettings:
        business = BusinessSettings.load()
        business.name = "Trimora"
        business.tagline = "Precision grooming in the heart of Brussels"
        business.address_line = "Rue de Flandre 42"
        business.postal_code = "1000"
        business.city = "Brussels"
        business.country = "Belgium"
        business.maps_url = "https://www.openstreetmap.org/search?query=Rue%20de%20Flandre%2042%2C%201000%20Brussels"
        business.email = "hello@trimora.example"
        business.phone = "+32 2 123 45 67"
        business.instagram_url = "https://www.instagram.com/"
        business.facebook_url = "https://www.facebook.com/"
        business.tiktok_url = "https://www.tiktok.com/"
        business.save()
        for weekday, hours in DEFAULT_OPENING_HOURS.items():
            OpeningHours.objects.update_or_create(
                settings=business,
                day_of_week=weekday,
                defaults={
                    "is_closed": hours is None,
                    "open_time": hours[0] if hours else None,
                    "close_time": hours[1] if hours else None,
                },
            )
        return business

    def _attach(self, field, folder: str, slug: str) -> None:
        path = SEED_MEDIA / folder / f"{slug}.webp"
        if path.exists():
            with path.open("rb") as handle:
                field.save(path.name, File(handle), save=True)

    def _seed_services(self, with_images: bool) -> dict[str, Service]:
        services = {}
        for order, data in enumerate(SERVICES):
            service = Service.objects.create(
                name=data["name"],
                slug=data["slug"],
                description=data["description"],
                price=Decimal(data["price"]),
                duration_minutes=data["duration"],
                is_featured=data["featured"],
                display_order=order,
            )
            if with_images:
                self._attach(service.image, "services", data["slug"])
            services[data["slug"]] = service
        return services

    def _seed_barbers(self, services: dict[str, Service], with_images: bool) -> list[Barber]:
        barbers = []
        for order, data in enumerate(BARBERS):
            barber = Barber.objects.create(
                full_name=data["full_name"],
                slug=data["slug"],
                title=data["title"],
                bio=data["bio"],
                years_experience=data["years"],
                specialties=data["specialties"],
                display_order=order,
            )
            barber.services.set([services[slug] for slug in data["services"]])
            for weekday, (start, end, break_start, break_end) in data["hours"].items():
                WorkingHours.objects.create(
                    barber=barber,
                    day_of_week=weekday,
                    start_time=_t(start),
                    end_time=_t(end),
                    break_start=_t(break_start),
                    break_end=_t(break_end),
                )
            if with_images:
                self._attach(barber.photo, "barbers", data["slug"])
            barbers.append(barber)
        return barbers

    def _seed_blocked_time(self, business: BusinessSettings, barbers: list[Barber]) -> None:
        tz = business.tzinfo
        today = timezone.localdate(timezone=tz)

        # Belgian public holidays within the booking window: the whole shop is closed.
        for year in (today.year, today.year + 1):
            for month, day, reason in [(12, 25, "Christmas Day"), (1, 1, "New Year's Day"), (7, 21, "Belgian National Day")]:
                holiday = date(year, month, day)
                if today <= holiday <= today + timedelta(days=business.booking_window_days):
                    BlockedTimeSlot.objects.create(
                        kind=BlockedTimeSlot.Kind.HOLIDAY,
                        start_time=local_to_utc(holiday, time.min, tz),
                        end_time=local_to_utc(holiday + timedelta(days=1), time.min, tz),
                        reason=reason,
                    )

        def next_weekday(weekday: int, weeks_ahead: int = 1) -> date:
            days = (weekday - today.weekday()) % 7 or 7
            return today + timedelta(days=days + 7 * (weeks_ahead - 1))

        marco, liam, yasmine, _noah = barbers
        leave_start = next_weekday(2, weeks_ahead=2)  # Wednesday in two weeks
        BlockedTimeSlot.objects.create(
            barber=liam,
            kind=BlockedTimeSlot.Kind.ABSENCE,
            start_time=local_to_utc(leave_start, time.min, tz),
            end_time=local_to_utc(leave_start + timedelta(days=3), time.min, tz),
            reason="Annual leave",
        )
        training_day = next_weekday(3)  # next Thursday
        BlockedTimeSlot.objects.create(
            barber=yasmine,
            kind=BlockedTimeSlot.Kind.OTHER,
            start_time=local_to_utc(training_day, time(13, 0), tz),
            end_time=local_to_utc(training_day, time(17, 0), tz),
            reason="Training course",
        )
        appointment_day = next_weekday(4)  # next Friday
        BlockedTimeSlot.objects.create(
            barber=marco,
            kind=BlockedTimeSlot.Kind.BREAK,
            start_time=local_to_utc(appointment_day, time(10, 0), tz),
            end_time=local_to_utc(appointment_day, time(11, 0), tz),
            reason="Supplier meeting",
        )

    def _seed_barber_logins(self) -> None:
        """Give each demo barber a staff login that sees only their own schedule."""
        if not settings.DEBUG:
            return
        User = get_user_model()
        group, _ = Group.objects.get_or_create(name=BARBER_GROUP)
        created = []
        for data in BARBERS:
            barber = Barber.objects.filter(slug=data["slug"], user__isnull=True).first()
            if barber is None:  # not a demo barber any more, or already linked
                continue
            username = data["full_name"].split(" ")[0].lower()
            user, is_new = User.objects.get_or_create(username=username, defaults={"is_staff": True})
            if is_new:
                user.set_password(DEMO_BARBER_PASSWORD)
                user.save(update_fields=["password"])
                created.append(username)
            elif hasattr(user, "barber_profile") or user.is_superuser:
                continue  # an account with that name already has another role: leave it alone
            user.groups.add(group)
            barber.user = user
            barber.save(update_fields=["user"])
        if created:
            self.stdout.write(
                f"Demo barber logins: {', '.join(created)} (password: {DEMO_BARBER_PASSWORD})."
            )

    def _seed_demo_customer(self) -> None:
        """A customer account with a few appointments in it, to try "My account"."""
        if not settings.DEBUG:
            return
        User = get_user_model()
        user = User.objects.filter(username=DEMO_CUSTOMER_EMAIL).first()
        if user is None:
            user = User.objects.create_user(
                username=DEMO_CUSTOMER_EMAIL,
                email=DEMO_CUSTOMER_EMAIL,
                password=DEMO_BARBER_PASSWORD,
                first_name=DEMO_CUSTOMER["first_name"],
                last_name=DEMO_CUSTOMER["last_name"],
            )
            CustomerProfile.objects.create(
                user=user, phone=DEMO_CUSTOMER["phone"], privacy_accepted_at=timezone.now()
            )
        elif not CustomerProfile.objects.filter(user=user).exists():
            return  # an account with that name has another role: leave it alone
        if user.customer_appointments.exists():
            return  # already set up (a --reset deletes the appointments: then relink)
        now = timezone.now()
        guests = Appointment.objects.filter(customer__isnull=True, anonymized_at__isnull=True)

        def on_different_days(queryset, count: int) -> list[Appointment]:
            # One person is in one chair at a time: take each from another day.
            chosen, days = [], set()
            for appointment in queryset[:200]:
                day = timezone.localdate(appointment.start_time)
                if day not in days:
                    chosen.append(appointment)
                    days.add(day)
                if len(chosen) == count:
                    break
            return chosen

        mine = [
            *on_different_days(
                guests.filter(status=AppointmentStatus.CONFIRMED, start_time__gt=now).order_by("start_time"), 2
            ),
            *on_different_days(
                guests.filter(status=AppointmentStatus.COMPLETED, start_time__lt=now).order_by("-start_time"), 2
            ),
        ]
        for appointment in mine:
            appointment.customer = user
            appointment.customer_name = user.get_full_name()
            appointment.customer_email = user.email
            appointment.customer_phone = DEMO_CUSTOMER["phone"]
            appointment.source = BookingSource.ONLINE
            appointment.save(
                update_fields=[
                    "customer", "customer_name", "customer_email", "customer_phone", "source", "updated_at",
                ]
            )
        self.stdout.write(
            f"Demo customer login: {DEMO_CUSTOMER_EMAIL} (password: {DEMO_BARBER_PASSWORD}), "
            f"with {len(mine)} appointments."
        )

    def _random_customer(self, rng: random.Random) -> tuple[str, str, str]:
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        email = f"{first}.{last}{rng.randint(1, 99)}@example.com".lower()
        phone = f"+32 4{rng.randint(70, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)}"
        return f"{first} {last}", email, phone

    def _seed_appointments(self, business, services, barbers, rng) -> tuple[int, int]:
        tz = business.tzinfo
        today = timezone.localdate(timezone=tz)
        now = timezone.now()
        service_list = list(services.values())
        future = past = 0

        for offset in range(-21, 15):
            day = today + timedelta(days=offset)
            is_past = day < today
            # Pretend "now" is just before that day so the engine returns its slots.
            simulated_now = (
                datetime.combine(day, time.min, tzinfo=tz) - timedelta(hours=2) if day <= today else now
            )
            occupancy = 0.45 if is_past else max(0.12, 0.4 - offset * 0.02)

            for barber in barbers:
                offered = [service for service in service_list if barber.services.filter(pk=service.pk).exists()]
                attempts = 0
                while attempts < 12:
                    attempts += 1
                    service = rng.choice(offered)
                    slots = get_available_slots(
                        service=service, day=day, barber=barber, now=simulated_now, business=business
                    )
                    if day == today:
                        slots = [slot for slot in slots if slot.start > now]
                    if not slots or rng.random() > occupancy:
                        continue
                    slot = rng.choice(slots)
                    name, email, phone = self._random_customer(rng)
                    if is_past or slot.start <= now:
                        status = rng.choices(
                            [AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW, AppointmentStatus.CANCELLED],
                            weights=[86, 6, 8],
                        )[0]
                    else:
                        status = rng.choices(
                            [AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED], weights=[93, 7]
                        )[0]
                    Appointment.objects.create(
                        customer_name=name,
                        customer_email=email,
                        customer_phone=phone,
                        service=service,
                        barber=barber,
                        start_time=slot.start,
                        end_time=slot.end,
                        duration_minutes=service.duration_minutes,
                        price_at_booking=service.price,
                        status=status,
                        source=rng.choice([BookingSource.ONLINE, BookingSource.ONLINE, BookingSource.STAFF]),
                        policy_accepted_at=slot.start - timedelta(days=rng.randint(1, 10)),
                        confirmation_email_status=EmailStatus.SKIPPED,
                        cancelled_at=now if status == AppointmentStatus.CANCELLED else None,
                    )
                    if is_past:
                        past += 1
                    else:
                        future += 1
        return future, past
