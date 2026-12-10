"""Unit tests for the scheduling engine (apps.scheduling.availability)."""

from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone

import pytest
from django.utils import timezone

from apps.scheduling.availability import (
    Interval,
    align_to_grid,
    get_available_slots,
    subtract_intervals,
    validate_slot,
)
from apps.scheduling.exceptions import BookingError, SlotUnavailable
from apps.scheduling.models import AppointmentStatus, BlockedTimeSlot

from .conftest import TZ, at, make_appointment, make_barber, next_weekday

UTC = dt_timezone.utc
pytestmark = pytest.mark.django_db


def times(slots):
    return [slot.start.astimezone(TZ).strftime("%H:%M") for slot in slots]


def early_now(day: date) -> datetime:
    """A 'now' safely before `day`, so notice rules don't hide morning slots."""
    return at(day - timedelta(days=1), "08:00")


# --------------------------------------------------------------- interval maths
def test_subtract_intervals_splits_and_trims():
    base = datetime(2030, 1, 1, 9, tzinfo=UTC)
    h = lambda n: base + timedelta(hours=n)  # noqa: E731
    windows = [Interval(h(0), h(9))]
    busy = [Interval(h(3), h(4)), Interval(h(-1), h(1)), Interval(h(8), h(10))]
    assert subtract_intervals(windows, busy) == [Interval(h(1), h(3)), Interval(h(4), h(8))]


def test_subtract_intervals_full_cover_leaves_nothing():
    base = datetime(2030, 1, 1, 9, tzinfo=UTC)
    windows = [Interval(base, base + timedelta(hours=2))]
    assert subtract_intervals(windows, [Interval(base - timedelta(hours=1), base + timedelta(hours=3))]) == []


def test_align_to_grid_rounds_up_in_local_time():
    moment = at(date(2030, 1, 8), "10:07")
    assert align_to_grid(moment, 15, TZ).astimezone(TZ).strftime("%H:%M") == "10:15"
    exact = at(date(2030, 1, 8), "10:30")
    assert align_to_grid(exact, 15, TZ) == exact


# ------------------------------------------------------------- working hours
def test_slots_follow_working_hours_and_daily_break(barber, haircut, booking_day):
    slots = get_available_slots(service=haircut, day=booking_day, barber=barber, now=early_now(booking_day))
    labels = times(slots)
    assert labels[0] == "09:00"
    assert labels[-1] == "17:30"  # 17:30 + 30 min = 18:00 closing
    assert "11:30" in labels  # ends exactly when the break starts
    assert "11:45" not in labels  # would run into the 12:00 break
    assert not any("12:00" <= label < "13:00" for label in labels)
    assert "13:00" in labels


def test_slots_are_limited_by_shop_opening_hours(business, haircut, booking_day):
    early_bird = make_barber("Early Bird", [haircut], start="07:00", end="21:00", break_=None)
    labels = times(get_available_slots(service=haircut, day=booking_day, barber=early_bird, now=early_now(booking_day)))
    assert labels[0] == "09:00"  # shop opens at 09:00
    assert labels[-1] == "18:30"  # shop closes at 19:00


def test_no_slots_when_shop_closed(barber, haircut):
    sunday = next_weekday(6)
    assert get_available_slots(service=haircut, day=sunday, barber=barber, now=early_now(sunday)) == []


def test_no_slots_on_barbers_day_off(business, haircut):
    part_timer = make_barber("Part Timer", [haircut], days=[0, 2])  # Mon & Wed only
    tuesday = next_weekday(1)
    assert get_available_slots(service=haircut, day=tuesday, barber=part_timer, now=early_now(tuesday)) == []


def test_inactive_working_hours_are_ignored(barber, haircut, booking_day):
    barber.working_hours.filter(day_of_week=booking_day.weekday()).update(is_active=False)
    assert get_available_slots(service=haircut, day=booking_day, barber=barber, now=early_now(booking_day)) == []


# ------------------------------------------------------------- bookings & blocks
def test_existing_appointment_removes_overlapping_slots(barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    labels = times(get_available_slots(service=haircut, day=booking_day, barber=barber, now=early_now(booking_day)))
    assert "09:30" in labels  # ends 10:00: back-to-back is fine
    assert "09:45" not in labels and "10:00" not in labels and "10:15" not in labels
    assert "10:30" in labels


@pytest.mark.parametrize("status", [AppointmentStatus.CANCELLED, AppointmentStatus.NO_SHOW])
def test_cancelled_and_no_show_appointments_free_the_slot(barber, haircut, booking_day, status):
    make_appointment(barber, haircut, at(booking_day, "10:00"), status=status)
    labels = times(get_available_slots(service=haircut, day=booking_day, barber=barber, now=early_now(booking_day)))
    assert "10:00" in labels


def test_longer_services_need_a_long_enough_gap(barber, premium, booking_day):
    labels = times(get_available_slots(service=premium, day=booking_day, barber=barber, now=early_now(booking_day)))
    assert "10:30" in labels  # 10:30–12:00 fits before the break
    assert "10:45" not in labels  # would overlap the break
    assert labels[-1] == "16:30"  # 16:30–18:00


def test_barber_absence_blocks_time(barber, haircut, booking_day):
    BlockedTimeSlot.objects.create(
        barber=barber, kind=BlockedTimeSlot.Kind.ABSENCE,
        start_time=at(booking_day, "14:00"), end_time=at(booking_day, "16:00"), reason="Dentist",
    )
    labels = times(get_available_slots(service=haircut, day=booking_day, barber=barber, now=early_now(booking_day)))
    assert "13:30" in labels
    assert not any("13:45" <= label < "16:00" for label in labels)
    assert "16:00" in labels


def test_shop_wide_holiday_blocks_every_barber(barber, second_barber, haircut, booking_day):
    BlockedTimeSlot.objects.create(
        barber=None, kind=BlockedTimeSlot.Kind.HOLIDAY,
        start_time=at(booking_day, "00:00"), end_time=at(booking_day + timedelta(days=1), "00:00"),
        reason="Public holiday",
    )
    assert get_available_slots(service=haircut, day=booking_day, now=early_now(booking_day)) == []


# ---------------------------------------------------------- time-related rules
def test_past_days_have_no_slots(barber, haircut):
    yesterday = timezone.localdate(timezone=TZ) - timedelta(days=1)
    assert get_available_slots(service=haircut, day=yesterday, barber=barber) == []


def test_minimum_notice_hides_imminent_slots(barber, haircut, booking_day):
    now = at(booking_day, "10:20")
    labels = times(get_available_slots(service=haircut, day=booking_day, barber=barber, now=now))
    assert labels[0] == "11:30"  # 10:20 + 60 min notice → 11:20 → next grid slot


def test_days_beyond_booking_window_have_no_slots(barber, haircut, business):
    far = timezone.localdate(timezone=TZ) + timedelta(days=business.booking_window_days + 7)
    assert get_available_slots(service=haircut, day=far, barber=barber) == []


def test_dst_change_is_handled(barber, haircut):
    """Europe/Brussels switches to summer time on 28 March 2027."""
    before, after = date(2027, 3, 26), date(2027, 3, 29)  # Friday / Monday
    now = datetime(2027, 3, 20, 8, tzinfo=TZ)
    friday = get_available_slots(service=haircut, day=before, barber=barber, now=now)
    monday = get_available_slots(service=haircut, day=after, barber=barber, now=now)
    assert friday[0].start.astimezone(UTC).hour == 8  # 09:00 CET = 08:00 UTC
    assert monday[0].start.astimezone(UTC).hour == 7  # 09:00 CEST = 07:00 UTC
    assert times(monday)[0] == "09:00"


# ------------------------------------------------------------ any barber
def test_any_barber_merges_availability(barber, second_barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    slots = get_available_slots(service=haircut, day=booking_day, now=early_now(booking_day))
    by_time = {slot.start.astimezone(TZ).strftime("%H:%M"): slot.barber_ids for slot in slots}
    assert by_time["10:00"] == (second_barber.pk,)
    assert set(by_time["09:00"]) == {barber.pk, second_barber.pk}


def test_only_barbers_offering_the_service_are_considered(barber, second_barber, beard_trim, booking_day):
    slots = get_available_slots(service=beard_trim, day=booking_day, now=early_now(booking_day))
    assert slots and all(slot.barber_ids == (barber.pk,) for slot in slots)
    assert get_available_slots(service=beard_trim, day=booking_day, barber=second_barber) == []


def test_inactive_barbers_and_services_are_not_bookable(barber, haircut, booking_day):
    barber.is_active = False
    barber.save()
    assert get_available_slots(service=haircut, day=booking_day, now=early_now(booking_day)) == []
    barber.is_active = True
    barber.save()
    haircut.is_active = False
    haircut.save()
    assert get_available_slots(service=haircut, day=booking_day, now=early_now(booking_day)) == []


# ------------------------------------------------------------ validate_slot
def test_validate_slot_accepts_a_free_slot(barber, haircut, booking_day):
    end = validate_slot(barber=barber, service=haircut, start=at(booking_day, "10:00"), now=early_now(booking_day))
    assert end == at(booking_day, "10:30")


@pytest.mark.parametrize("hhmm", ["07:00", "12:15", "17:45"])
def test_validate_slot_rejects_outside_working_hours(barber, haircut, booking_day, hhmm):
    with pytest.raises(SlotUnavailable) as exc:
        validate_slot(barber=barber, service=haircut, start=at(booking_day, hhmm), now=early_now(booking_day))
    assert exc.value.code == "outside_working_hours"


def test_validate_slot_rejects_past_times(barber, haircut, booking_day):
    with pytest.raises(BookingError) as exc:
        validate_slot(barber=barber, service=haircut, start=at(booking_day, "10:00"), now=at(booking_day, "11:00"))
    assert exc.value.code == "past_appointment"


def test_staff_may_use_off_grid_times_but_customers_may_not(barber, haircut, booking_day):
    start = at(booking_day, "10:20")
    with pytest.raises(BookingError) as exc:
        validate_slot(barber=barber, service=haircut, start=start, now=early_now(booking_day))
    assert exc.value.code == "invalid_start_time"
    assert validate_slot(
        barber=barber, service=haircut, start=start, now=early_now(booking_day), enforce_booking_rules=False
    ) == at(booking_day, "10:50")


def test_validate_slot_ignores_the_appointment_being_moved(barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    with pytest.raises(SlotUnavailable):
        validate_slot(barber=barber, service=haircut, start=at(booking_day, "10:15"), now=early_now(booking_day))
    validate_slot(
        barber=barber, service=haircut, start=at(booking_day, "10:15"), now=early_now(booking_day),
        exclude_appointment_id=appointment.pk,
    )


def test_validate_slot_requires_the_barber_to_offer_the_service(second_barber, beard_trim, booking_day):
    with pytest.raises(BookingError) as exc:
        validate_slot(barber=second_barber, service=beard_trim, start=at(booking_day, "10:00"), now=early_now(booking_day))
    assert exc.value.code == "service_not_offered"


def test_working_hours_model_validation(barber):
    from django.core.exceptions import ValidationError

    from apps.scheduling.models import WorkingHours

    shift = WorkingHours(barber=barber, day_of_week=6, start_time=time(10), end_time=time(9))
    with pytest.raises(ValidationError):
        shift.full_clean()
    shift = WorkingHours(
        barber=barber, day_of_week=6, start_time=time(9), end_time=time(17), break_start=time(8), break_end=time(9, 30)
    )
    with pytest.raises(ValidationError):
        shift.full_clean()
