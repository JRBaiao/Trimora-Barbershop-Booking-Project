"""Customer data protection, retention and HTTP security controls."""

import json
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.scheduling.models import Appointment
from apps.scheduling.privacy import ANONYMISED_NAME

from .conftest import at, make_appointment

pytestmark = pytest.mark.django_db
URL = "/api/v1/appointments/"


@pytest.fixture
def existing(barber, haircut, booking_day):
    return make_appointment(
        barber, haircut, at(booking_day, "15:00"),
        customer_name="Private Person", email="private.person@example.com",
    )


def test_appointments_cannot_be_listed_or_retrieved(api_client, existing):
    assert api_client.get(URL).status_code == 405
    assert api_client.get(f"{URL}{existing.reference}/").status_code == 404
    assert api_client.get(f"{URL}{existing.pk}/").status_code == 404


def test_logged_in_staff_cannot_read_appointments_through_the_public_api(admin_client, existing):
    assert admin_client.get(URL).status_code == 405


def test_public_endpoints_never_expose_customer_data(api_client, existing, haircut, barber, booking_day):
    responses = [
        api_client.get("/api/v1/services/"),
        api_client.get("/api/v1/barbers/"),
        api_client.get(f"/api/v1/barbers/{barber.pk}/"),
        api_client.get("/api/v1/business/settings/"),
        api_client.get("/api/v1/availability/", {"service": haircut.pk, "date": booking_day.isoformat()}),
        api_client.get(f"/api/v1/barbers/{barber.pk}/availability/", {"service": haircut.pk, "date": booking_day.isoformat()}),
    ]
    for response in responses:
        assert response.status_code == 200
        text = json.dumps(response.json())
        assert "private.person@example.com" not in text
        assert "Private Person" not in text
        assert existing.reference not in text


def test_booking_response_only_contains_the_bookers_own_data(api_client, existing, booking_payload):
    body = api_client.post(URL, booking_payload, format="json").json()
    text = json.dumps(body)
    assert "private.person@example.com" not in text
    assert existing.reference not in text
    assert body["customer"]["email"] == booking_payload["customer_email"]


def test_conflict_errors_do_not_reveal_who_holds_the_slot(api_client, existing, booking_payload, booking_day):
    booking_payload["start"] = at(booking_day, "15:00").isoformat()
    response = api_client.post(URL, booking_payload, format="json")
    assert response.status_code == 409
    assert "Private Person" not in response.content.decode()


def test_retention_command_anonymises_old_appointments(barber, haircut, business):
    business.data_retention_days = 365
    business.save()
    old = make_appointment(barber, haircut, timezone.now() - timedelta(days=400), email="old@example.com",
                           customer_name="Old Customer")
    recent = make_appointment(barber, haircut, timezone.now() - timedelta(days=30), email="recent@example.com")

    out = StringIO()
    call_command("purge_customer_data", "--dry-run", stdout=out)
    assert "1 appointment(s)" in out.getvalue()
    old.refresh_from_db()
    assert old.customer_email == "old@example.com"

    call_command("purge_customer_data", stdout=StringIO())
    old.refresh_from_db()
    recent.refresh_from_db()
    assert old.customer_name == ANONYMISED_NAME
    assert (old.customer_email, old.customer_phone, old.customer_notes) == ("", "", "")
    assert old.anonymized_at is not None
    assert old.price_at_booking == haircut.price  # business record kept
    assert recent.customer_email == "recent@example.com"


def test_cors_is_closed_by_default(api_client, haircut):
    response = api_client.get("/api/v1/services/", HTTP_ORIGIN="https://evil.example")
    assert "Access-Control-Allow-Origin" not in response


@override_settings(CORS_ALLOWED_ORIGINS=["https://trimora.example"])
def test_cors_allows_only_configured_origins(api_client, haircut):
    allowed = api_client.get("/api/v1/services/", HTTP_ORIGIN="https://trimora.example")
    denied = api_client.get("/api/v1/services/", HTTP_ORIGIN="https://evil.example")
    assert allowed["Access-Control-Allow-Origin"] == "https://trimora.example"
    assert "Access-Control-Allow-Origin" not in denied


def test_security_headers(api_client, haircut):
    response = api_client.get("/api/v1/services/")
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_admin_forms_require_csrf_tokens(barber, haircut, booking_day, superuser):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    client.force_login(superuser)
    response = client.post("/admin/scheduling/appointment/add/", {"customer_name": "x"})
    assert response.status_code == 403


def test_sql_injection_attempts_are_treated_as_data(api_client, barber, haircut):
    response = api_client.get("/api/v1/barbers/", {"service": "1 OR 1=1"})
    assert response.status_code == 400
    response = api_client.get("/api/v1/availability/", {"service": "1; DROP TABLE catalog_service;--", "date": "2030-01-01"})
    assert response.status_code == 400
    assert api_client.get("/api/v1/services/").status_code == 200


def test_health_endpoint(api_client, db):
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unexpected_errors_return_a_generic_json_error(api_client, haircut, monkeypatch):
    from apps.catalog import views

    def boom(self):
        raise RuntimeError("database password is hunter2")

    monkeypatch.setattr(views.ServiceViewSet, "get_queryset", boom)
    response = api_client.get("/api/v1/services/")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"
    assert "hunter2" not in response.content.decode()


def test_anonymised_appointments_keep_their_slot(existing):
    from apps.scheduling.privacy import anonymize_appointments

    anonymize_appointments(Appointment.objects.filter(pk=existing.pk))
    existing.refresh_from_db()
    assert existing.status == "CONFIRMED"
    assert existing.customer_name == ANONYMISED_NAME
