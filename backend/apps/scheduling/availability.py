"""Availability engine.

Free time for a barber on a given (local) date is computed as::

    (shop opening hours ∩ barber working hours) − daily break
        − blocked times (barber absences + shop-wide holidays)
        − active appointments

Bookable start times are then laid on a fixed local grid (every
`slot_interval_minutes`) wherever the whole service duration fits.

All arithmetic happens on timezone-aware UTC datetimes, so DST transitions are
handled by converting local wall-clock boundaries exactly once.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Barber, Service
from apps.core.models import BusinessSettings

from .exceptions import BookingError, SlotUnavailable
from .models import Appointment, BlockedTimeSlot, WorkingHours

UTC = dt_timezone.utc


@dataclass(frozen=True, order=True)
class Interval:
    start: datetime
    end: datetime

    def contains(self, start: datetime, end: datetime) -> bool:
        return self.start <= start and end <= self.end


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    barber_ids: tuple[int, ...]


def subtract_intervals(windows: Iterable[Interval], busy: Iterable[Interval]) -> list[Interval]:
    """Return the parts of `windows` not covered by any interval in `busy`."""
    busy_sorted = sorted(busy)
    result: list[Interval] = []
    for window in sorted(windows):
        cursor = window.start
        for block in busy_sorted:
            if block.end <= cursor:
                continue
            if block.start >= window.end:
                break
            if block.start > cursor:
                result.append(Interval(cursor, block.start))
            cursor = max(cursor, block.end)
            if cursor >= window.end:
                break
        if cursor < window.end:
            result.append(Interval(cursor, window.end))
    return result


def local_to_utc(day: date, at: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tzinfo=tz).astimezone(UTC)


def day_bounds(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    return local_to_utc(day, time.min, tz), local_to_utc(day + timedelta(days=1), time.min, tz)


def align_to_grid(moment: datetime, step_minutes: int, tz: ZoneInfo) -> datetime:
    """Round `moment` up to the next local time that is a multiple of the step."""
    local = moment.astimezone(tz)
    remainder = (local.hour * 60 + local.minute) % step_minutes
    if remainder == 0 and local.second == 0 and local.microsecond == 0:
        return moment.astimezone(UTC)
    aligned = local.replace(second=0, microsecond=0) + timedelta(minutes=step_minutes - remainder)
    return aligned.astimezone(UTC)


def is_on_grid(moment: datetime, step_minutes: int, tz: ZoneInfo) -> bool:
    local = moment.astimezone(tz)
    return (local.hour * 60 + local.minute) % step_minutes == 0 and local.second == 0 and local.microsecond == 0


def _humanize_minutes(minutes: int) -> str:
    if minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} hour{'s' if hours != 1 else ''}"
    return f"{minutes} minutes"


class DaySchedule:
    """Everything needed to answer availability questions for one local date.

    Loads working hours, blocked times and appointments for all requested
    barbers in a fixed number of queries.
    """

    def __init__(
        self,
        business: BusinessSettings,
        day: date,
        barbers: Sequence[Barber],
        *,
        exclude_appointment_id: int | None = None,
    ):
        self.business = business
        self.tz = business.tzinfo
        self.day = day
        self.day_start, self.day_end = day_bounds(day, self.tz)
        barber_ids = [barber.pk for barber in barbers]
        weekday = day.weekday()

        shop_hours = business.opening_hours_for(weekday)
        shifts = {
            shift.barber_id: shift
            for shift in WorkingHours.objects.filter(
                barber_id__in=barber_ids, day_of_week=weekday, is_active=True
            )
        }

        busy: dict[int, list[Interval]] = defaultdict(list)
        appointments = (
            Appointment.objects.blocking()
            .overlapping(self.day_start, self.day_end)
            .filter(barber_id__in=barber_ids)
        )
        if exclude_appointment_id is not None:
            appointments = appointments.exclude(pk=exclude_appointment_id)
        for barber_id, start, end in appointments.values_list("barber_id", "start_time", "end_time"):
            busy[barber_id].append(Interval(start, end))

        shop_blocks: list[Interval] = []
        blocks = BlockedTimeSlot.objects.filter(
            Q(barber_id__in=barber_ids) | Q(barber__isnull=True),
            start_time__lt=self.day_end,
            end_time__gt=self.day_start,
        )
        for barber_id, start, end in blocks.values_list("barber_id", "start_time", "end_time"):
            if barber_id is None:
                shop_blocks.append(Interval(start, end))
            else:
                busy[barber_id].append(Interval(start, end))

        # Working windows (hours minus the daily break), before bookings.
        self.windows: dict[int, list[Interval]] = {}
        # Bookable free time: windows minus appointments and blocked times.
        self.free: dict[int, list[Interval]] = {}
        for barber_id in barber_ids:
            shift = shifts.get(barber_id)
            windows: list[Interval] = []
            if shop_hours is not None and shift is not None:
                start_at = max(shop_hours.open_time, shift.start_time)
                end_at = min(shop_hours.close_time, shift.end_time)
                if start_at < end_at:
                    windows = [Interval(local_to_utc(day, start_at, self.tz), local_to_utc(day, end_at, self.tz))]
                    if shift.break_start and shift.break_end:
                        windows = subtract_intervals(
                            windows,
                            [
                                Interval(
                                    local_to_utc(day, shift.break_start, self.tz),
                                    local_to_utc(day, shift.break_end, self.tz),
                                )
                            ],
                        )
            self.windows[barber_id] = windows
            self.free[barber_id] = subtract_intervals(windows, busy[barber_id] + shop_blocks)


def eligible_barbers(service: Service, barber: Barber | None = None) -> list[Barber]:
    queryset = Barber.objects.active().filter(services=service).order_by("display_order", "pk")
    if barber is not None:
        queryset = queryset.filter(pk=barber.pk)
    return list(queryset)


def get_available_slots(
    *,
    service: Service,
    day: date,
    barber: Barber | None = None,
    now: datetime | None = None,
    business: BusinessSettings | None = None,
) -> list[Slot]:
    """Bookable start times on `day` (a date in the shop's timezone).

    With `barber=None` the result merges every barber offering the service;
    each slot lists which barbers are free at that time.
    """
    business = business or BusinessSettings.load()
    now = now or timezone.now()
    tz = business.tzinfo
    today = now.astimezone(tz).date()
    if day < today or day > today + timedelta(days=business.booking_window_days):
        return []
    if not service.is_active:
        return []

    barbers = eligible_barbers(service, barber)
    if not barbers:
        return []

    schedule = DaySchedule(business, day, barbers)
    duration = timedelta(minutes=service.duration_minutes)
    step = timedelta(minutes=business.slot_interval_minutes)
    earliest = now + timedelta(minutes=business.min_booking_notice_minutes)

    by_start: dict[datetime, list[int]] = defaultdict(list)
    for candidate in barbers:
        for interval in schedule.free[candidate.pk]:
            moment = align_to_grid(interval.start, business.slot_interval_minutes, tz)
            while moment + duration <= interval.end:
                if moment >= earliest:
                    by_start[moment].append(candidate.pk)
                moment += step

    return [
        Slot(start=start, end=start + duration, barber_ids=tuple(ids))
        for start, ids in sorted(by_start.items())
    ]


def validate_slot(
    *,
    barber: Barber,
    service: Service,
    start: datetime,
    duration_minutes: int | None = None,
    exclude_appointment_id: int | None = None,
    now: datetime | None = None,
    business: BusinessSettings | None = None,
    enforce_booking_rules: bool = True,
) -> datetime:
    """Raise unless `barber` can perform `service` starting at `start`.

    Used for public bookings (with `enforce_booking_rules=True`, which adds the
    minimum notice, booking window and start-time grid) and for staff changes
    in the admin. Returns the appointment end time.
    """
    business = business or BusinessSettings.load()
    now = now or timezone.now()
    tz = business.tzinfo

    if timezone.is_naive(start):
        raise BookingError("The start time must include a timezone.", code="invalid_start_time", field="start")
    duration = duration_minutes or service.duration_minutes
    end = start + timedelta(minutes=duration)

    if not service.is_active:
        raise BookingError("This service is not currently available.", code="service_unavailable", field="service")
    if not barber.is_active:
        raise BookingError(
            f"{barber.full_name} is not currently taking bookings.", code="barber_unavailable", field="barber"
        )
    if not barber.services.filter(pk=service.pk).exists():
        raise BookingError(
            f"{barber.full_name} does not offer {service.name}.", code="service_not_offered", field="barber"
        )
    if start <= now:
        raise BookingError("Appointments cannot be booked in the past.", code="past_appointment", field="start")

    local_start = start.astimezone(tz)
    if enforce_booking_rules:
        notice = business.min_booking_notice_minutes
        if start < now + timedelta(minutes=notice):
            raise BookingError(
                f"Online bookings need at least {_humanize_minutes(notice)} notice. "
                "Please call us for last-minute appointments.",
                code="insufficient_notice",
                field="start",
            )
        last_day = now.astimezone(tz).date() + timedelta(days=business.booking_window_days)
        if local_start.date() > last_day:
            raise BookingError(
                f"Appointments can be booked up to {business.booking_window_days} days in advance.",
                code="outside_booking_window",
                field="start",
            )
        if not is_on_grid(start, business.slot_interval_minutes, tz):
            raise BookingError(
                "Please choose one of the available start times.", code="invalid_start_time", field="start"
            )

    schedule = DaySchedule(business, local_start.date(), [barber], exclude_appointment_id=exclude_appointment_id)
    if not any(window.contains(start, end) for window in schedule.windows[barber.pk]):
        raise SlotUnavailable(
            f"The selected time is outside {barber.full_name}'s working hours.",
            code="outside_working_hours",
            field="start",
        )
    if not any(window.contains(start, end) for window in schedule.free[barber.pk]):
        raise SlotUnavailable(field="start")
    return end
