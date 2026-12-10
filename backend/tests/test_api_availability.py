"""GET /api/v1/availability/ and /api/v1/barbers/{id}/availability/."""

from datetime import timedelta

import pytest
from django.utils import timezone

from .conftest import TZ, at, make_appointment

pytestmark = pytest.mark.django_db


def test_availability_for_any_barber(api_client, barber, second_barber, haircut, booking_day):
    response = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": booking_day.isoformat()})
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == booking_day.isoformat()
    assert body["timezone"] == "Europe/Brussels"
    assert body["service"] == {"id": haircut.pk, "name": "Classic Haircut", "duration_minutes": 30, "price": "25.00"}
    assert body["barber"] is None
    first = body["slots"][0]
    assert first["time"] == "09:00"
    assert first["start"] == at(booking_day, "09:00").isoformat()
    assert first["end"] == at(booking_day, "09:30").isoformat()
    assert set(first["barber_ids"]) == {barber.pk, second_barber.pk}


def test_availability_filtered_by_barber(api_client, barber, second_barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "09:00"))
    params = {"service": haircut.pk, "date": booking_day.isoformat(), "barber": barber.pk}
    body = api_client.get("/api/v1/availability/", params).json()
    assert body["barber"] == barber.pk
    times = [slot["time"] for slot in body["slots"]]
    assert "09:00" not in times and "09:30" in times
    assert all(slot["barber_ids"] == [barber.pk] for slot in body["slots"])


def test_barber_availability_endpoint(api_client, barber, haircut, booking_day):
    response = api_client.get(
        f"/api/v1/barbers/{barber.pk}/availability/", {"service": haircut.pk, "date": booking_day.isoformat()}
    )
    assert response.status_code == 200
    assert response.json()["barber"] == barber.pk
    assert response.json()["slots"][0]["time"] == "09:00"


def test_barber_availability_rejects_services_the_barber_does_not_offer(api_client, second_barber, beard_trim, booking_day):
    response = api_client.get(
        f"/api/v1/barbers/{second_barber.pk}/availability/",
        {"service": beard_trim.pk, "date": booking_day.isoformat()},
    )
    assert response.status_code == 400
    assert "barber" in response.json()["error"]["fields"]


def test_availability_requires_service_and_date(api_client, barber):
    response = api_client.get("/api/v1/availability/")
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert set(error["fields"]) == {"service", "date"}


@pytest.mark.parametrize("value", ["2026-13-45", "tomorrow", "10/12/2026"])
def test_availability_rejects_malformed_dates(api_client, barber, haircut, value):
    response = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": value})
    assert response.status_code == 400
    assert "date" in response.json()["error"]["fields"]


def test_availability_rejects_past_dates(api_client, barber, haircut):
    yesterday = timezone.localdate(timezone=TZ) - timedelta(days=1)
    response = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": yesterday.isoformat()})
    assert response.status_code == 400
    assert response.json()["error"]["fields"]["date"] == ["Please choose today or a future date."]


def test_availability_rejects_dates_beyond_booking_window(api_client, barber, haircut, business):
    far = timezone.localdate(timezone=TZ) + timedelta(days=business.booking_window_days + 1)
    response = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": far.isoformat()})
    assert response.status_code == 400


def test_availability_unknown_or_inactive_service(api_client, barber, haircut, booking_day):
    haircut.is_active = False
    haircut.save()
    response = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": booking_day.isoformat()})
    assert response.status_code == 400
    assert response.json()["error"]["fields"]["service"] == ["This service is not available."]


def test_closed_day_returns_empty_slot_list(api_client, barber, haircut):
    from .conftest import next_weekday

    sunday = next_weekday(6)
    body = api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": sunday.isoformat()}).json()
    assert body["slots"] == []
