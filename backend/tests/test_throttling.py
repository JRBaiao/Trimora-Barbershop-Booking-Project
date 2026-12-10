"""Rate limiting on the public booking and availability endpoints."""

import uuid

import pytest
from django.conf import settings
from django.test import override_settings

pytestmark = pytest.mark.django_db


def rates(**overrides):
    base = dict(settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"])
    base.update(overrides)
    return {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": base}


def fresh(payload):
    return {**payload, "idempotency_key": str(uuid.uuid4())}


def test_booking_endpoint_is_rate_limited(api_client, booking_payload):
    with override_settings(REST_FRAMEWORK=rates(booking_burst="2/min")):
        statuses = [
            api_client.post("/api/v1/appointments/", fresh(booking_payload), format="json").status_code
            for _ in range(3)
        ]
        assert statuses[-1] == 429
        response = api_client.post("/api/v1/appointments/", fresh(booking_payload), format="json")
    body = response.json()
    assert body["error"]["code"] == "rate_limited"
    assert "Too many requests" in body["error"]["message"]
    assert "Retry-After" in response


def test_availability_endpoint_is_rate_limited(api_client, barber, haircut, booking_day):
    params = {"service": haircut.pk, "date": booking_day.isoformat()}
    with override_settings(REST_FRAMEWORK=rates(availability="3/min")):
        statuses = [api_client.get("/api/v1/availability/", params).status_code for _ in range(4)]
    assert statuses == [200, 200, 200, 429]


def test_spoofed_forwarded_for_headers_do_not_bypass_limits(api_client, booking_payload):
    """With NUM_PROXIES=0 the X-Forwarded-For header is ignored."""
    with override_settings(REST_FRAMEWORK=rates(booking_burst="2/min")):
        statuses = [
            api_client.post(
                "/api/v1/appointments/", fresh(booking_payload), format="json",
                HTTP_X_FORWARDED_FOR=f"203.0.113.{index}",
            ).status_code
            for index in range(3)
        ]
    assert statuses[-1] == 429


def test_limits_are_per_client_behind_a_trusted_proxy(api_client, barber, haircut, booking_day):
    params = {"service": haircut.pk, "date": booking_day.isoformat()}
    with override_settings(REST_FRAMEWORK={**rates(availability="1/min"), "NUM_PROXIES": 1}):
        first = api_client.get("/api/v1/availability/", params, HTTP_X_FORWARDED_FOR="198.51.100.1")
        second = api_client.get("/api/v1/availability/", params, HTTP_X_FORWARDED_FOR="198.51.100.2")
        repeat = api_client.get("/api/v1/availability/", params, HTTP_X_FORWARDED_FOR="198.51.100.1")
    assert (first.status_code, second.status_code, repeat.status_code) == (200, 200, 429)
