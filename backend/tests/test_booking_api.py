"""POST /api/v1/appointments/: creation, validation and double-booking rules."""

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.utils import timezone

from apps.scheduling import booking as booking_module
from apps.scheduling.booking import BookingRequest, create_booking
from apps.scheduling.exceptions import SlotUnavailable
from apps.scheduling.models import Appointment, AppointmentStatus, BlockedTimeSlot, BookingSource

from .conftest import TZ, at, make_appointment

pytestmark = pytest.mark.django_db
URL = "/api/v1/appointments/"


def post(client, payload):
    return client.post(URL, payload, format="json")


def test_successful_booking(api_client, booking_payload, barber, haircut, booking_day):
    response = post(api_client, booking_payload)
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["reference"].startswith("TRM-") and len(body["reference"]) == 12
    assert body["status"] == "CONFIRMED"
    assert body["service"] == {"id": haircut.pk, "name": "Classic Haircut"}
    assert body["barber"]["id"] == barber.pk
    assert body["start"] == at(booking_day, "10:00").isoformat()
    assert body["end"] == at(booking_day, "10:30").isoformat()
    assert body["duration_minutes"] == 30
    assert body["price"] == "25.00"
    assert body["currency"] == "EUR"
    assert body["customer"] == {
        "name": "Jan Janssens", "email": "jan.janssens@example.com", "phone": "+32 470 12 34 56",
    }

    appointment = Appointment.objects.get(reference=body["reference"])
    assert appointment.status == AppointmentStatus.CONFIRMED
    assert appointment.source == BookingSource.ONLINE
    assert appointment.price_at_booking == Decimal("25.00")
    assert appointment.duration_minutes == 30
    assert appointment.end_time - appointment.start_time == timedelta(minutes=30)
    assert appointment.policy_accepted_at is not None
    # Stored in UTC
    assert appointment.start_time.utcoffset() == timedelta(0)


def test_price_and_duration_are_preserved_when_the_service_changes(api_client, booking_payload, haircut):
    reference = post(api_client, booking_payload).json()["reference"]
    haircut.price = Decimal("29.00")
    haircut.duration_minutes = 45
    haircut.save()
    appointment = Appointment.objects.get(reference=reference)
    assert appointment.price_at_booking == Decimal("25.00")
    assert appointment.duration_minutes == 30


def test_any_available_barber_assigns_the_least_busy_barber(
    api_client, booking_payload, barber, second_barber, haircut, booking_day
):
    make_appointment(barber, haircut, at(booking_day, "15:00"))
    booking_payload["barber"] = None
    response = post(api_client, booking_payload)
    assert response.status_code == 201
    assert response.json()["barber"]["id"] == second_barber.pk


def test_any_available_barber_falls_back_to_whoever_is_free(
    api_client, booking_payload, barber, second_barber, haircut, booking_day
):
    make_appointment(second_barber, haircut, at(booking_day, "10:00"))
    booking_payload["barber"] = None
    response = post(api_client, booking_payload)
    assert response.status_code == 201
    assert response.json()["barber"]["id"] == barber.pk


def test_double_booking_the_same_slot_is_rejected(api_client, booking_payload):
    assert post(api_client, booking_payload).status_code == 201
    second = {**booking_payload, "customer_email": "someone.else@example.com", "idempotency_key": str(uuid.uuid4())}
    response = post(api_client, second)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slot_unavailable"
    assert "no longer available" in response.json()["error"]["message"]
    assert Appointment.objects.count() == 1


def test_partially_overlapping_booking_is_rejected(api_client, booking_payload, barber, premium, booking_day):
    make_appointment(barber, premium, at(booking_day, "09:00"))  # 09:00–10:30
    response = post(api_client, booking_payload)  # 10:00–10:30
    assert response.status_code == 409


def test_back_to_back_bookings_are_allowed(api_client, booking_payload, booking_day):
    assert post(api_client, booking_payload).status_code == 201
    follow_up = {
        **booking_payload,
        "start": at(booking_day, "10:30").isoformat(),
        "customer_email": "next@example.com",
        "idempotency_key": str(uuid.uuid4()),
    }
    assert post(api_client, follow_up).status_code == 201


def test_cancelled_appointment_slot_can_be_rebooked(api_client, booking_payload, barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"), status=AppointmentStatus.CANCELLED)
    assert post(api_client, booking_payload).status_code == 201


# ----------------------------------------------------------- invalid dates
def test_booking_in_the_past_is_rejected(api_client, booking_payload):
    booking_payload["start"] = (timezone.now() - timedelta(days=1)).replace(minute=0, second=0, microsecond=0).isoformat()
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "past_appointment"
    assert response.json()["error"]["fields"] == {"start": ["Appointments cannot be booked in the past."]}


def test_booking_without_minimum_notice_is_rejected(api_client, booking_payload, business):
    business.min_booking_notice_minutes = 60 * 24 * 7
    business.save()
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "insufficient_notice"


def test_booking_beyond_booking_window_is_rejected(api_client, booking_payload, business, booking_day):
    business.booking_window_days = 1
    business.save()
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "outside_booking_window"


@pytest.mark.parametrize("hhmm", ["07:00", "12:00", "17:45", "20:00"])
def test_booking_outside_working_hours_is_rejected(api_client, booking_payload, booking_day, hhmm):
    booking_payload["start"] = at(booking_day, hhmm).isoformat()
    response = post(api_client, booking_payload)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "outside_working_hours"


def test_booking_on_a_closed_day_is_rejected(api_client, booking_payload):
    from .conftest import next_weekday

    booking_payload["start"] = at(next_weekday(6), "10:00").isoformat()
    assert post(api_client, booking_payload).status_code == 409


def test_booking_during_a_holiday_is_rejected(api_client, booking_payload, booking_day):
    BlockedTimeSlot.objects.create(
        kind=BlockedTimeSlot.Kind.HOLIDAY,
        start_time=at(booking_day, "00:00"),
        end_time=at(booking_day + timedelta(days=1), "00:00"),
    )
    response = post(api_client, booking_payload)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "slot_unavailable"


def test_off_grid_start_time_is_rejected(api_client, booking_payload, booking_day):
    booking_payload["start"] = at(booking_day, "10:07").isoformat()
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_start_time"


def test_barber_must_offer_the_service(api_client, booking_payload, second_barber, beard_trim):
    booking_payload.update(barber=second_barber.pk, service=beard_trim.pk)
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "service_not_offered"


def test_inactive_service_cannot_be_booked(api_client, booking_payload, haircut):
    haircut.is_active = False
    haircut.save()
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "service_unavailable"


# ---------------------------------------------------------- input validation
def test_required_fields(api_client, barber):
    response = post(api_client, {})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {"service", "start", "customer_name", "customer_email", "customer_phone", "accept_policy"} <= set(error["fields"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("customer_email", "not-an-email"),
        ("customer_phone", "call me maybe"),
        ("customer_phone", "12"),
        ("customer_name", "J"),
        ("customer_name", "<script>alert(1)</script>"),
        ("notes", "x" * 501),
        ("start", "next tuesday"),
        ("service", "abc"),
    ],
)
def test_invalid_fields_are_rejected(api_client, booking_payload, field, value):
    booking_payload[field] = value
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]
    assert Appointment.objects.count() == 0


def test_policy_must_be_accepted(api_client, booking_payload):
    booking_payload["accept_policy"] = False
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert response.json()["error"]["fields"]["accept_policy"] == [
        "Please accept the privacy notice and booking policy."
    ]


def test_honeypot_field_blocks_bots(api_client, booking_payload):
    booking_payload["website"] = "http://spam.example"
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert Appointment.objects.count() == 0


def test_notes_are_stored_as_plain_text_without_control_characters(api_client, booking_payload):
    booking_payload["notes"] = "  <b>Fade</b>\x07 please  "
    reference = post(api_client, booking_payload).json()["reference"]
    # Stored verbatim (escaped on output by React, the admin and email templates).
    assert Appointment.objects.get(reference=reference).customer_notes == "<b>Fade</b> please"


def test_null_bytes_are_rejected(api_client, booking_payload):
    booking_payload["notes"] = "fade\x00please"
    response = post(api_client, booking_payload)
    assert response.status_code == 400
    assert "notes" in response.json()["error"]["fields"]


def test_only_json_is_accepted(api_client, booking_payload):
    response = api_client.post(URL, booking_payload)  # multipart form data
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"


# ---------------------------------------------------- duplicate submissions
def test_resubmitting_the_same_request_returns_the_original_booking(api_client, booking_payload):
    first = post(api_client, booking_payload)
    second = post(api_client, booking_payload)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["reference"] == second.json()["reference"]
    assert Appointment.objects.count() == 1


def test_reusing_an_idempotency_key_for_a_different_booking_is_rejected(api_client, booking_payload, booking_day):
    assert post(api_client, booking_payload).status_code == 201
    other = {**booking_payload, "customer_email": "x@example.com", "start": at(booking_day, "11:00").isoformat()}
    response = post(api_client, other)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "idempotency_conflict"


def test_customer_cannot_hold_two_overlapping_appointments(
    api_client, booking_payload, barber, second_barber
):
    assert post(api_client, booking_payload).status_code == 201
    again = {**booking_payload, "barber": second_barber.pk, "idempotency_key": str(uuid.uuid4())}
    again["customer_email"] = booking_payload["customer_email"].upper()
    response = post(api_client, again)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_booking"


def test_database_constraint_is_the_last_line_of_defence(barber, haircut, booking_day):
    """Even if application checks were bypassed, PostgreSQL rejects the overlap."""
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    request = BookingRequest(
        service_id=haircut.pk,
        barber_id=barber.pk,
        start=at(booking_day, "10:15"),
        customer_name="Racing Customer",
        customer_email="race@example.com",
        customer_phone="+32 470 11 22 33",
    )
    with mock.patch.object(booking_module, "validate_slot", return_value=None):
        with pytest.raises(SlotUnavailable):
            create_booking(request)
    assert Appointment.objects.count() == 1


def test_naive_datetimes_are_interpreted_in_shop_time(api_client, booking_payload, booking_day):
    booking_payload["start"] = f"{booking_day.isoformat()}T10:00:00"
    body = post(api_client, booking_payload).json()
    assert body["start"] == at(booking_day, "10:00").isoformat()
    assert Appointment.objects.get().start_time == at(booking_day, "10:00").astimezone(TZ)
