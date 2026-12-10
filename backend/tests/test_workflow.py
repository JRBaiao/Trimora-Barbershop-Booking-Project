"""The complete customer journey through the public API, end to end."""

import uuid

import pytest
from django.core import mail

from apps.scheduling.models import Appointment, EmailStatus

pytestmark = pytest.mark.django_db


def test_complete_customer_booking_workflow(
    api_client, business, barber, second_barber, haircut, booking_day, django_capture_on_commit_callbacks
):
    # 1. The website loads business details and the service menu.
    settings_body = api_client.get("/api/v1/business/settings/").json()
    assert settings_body["name"] == "Trimora"
    services = api_client.get("/api/v1/services/").json()
    service = next(item for item in services if item["name"] == "Classic Haircut")

    # 2. Step 2: only barbers who offer the service are offered.
    barbers = api_client.get("/api/v1/barbers/", {"service": service["id"]}).json()
    assert {item["full_name"] for item in barbers} == {"Marco Ferreira", "Liam De Smet"}
    chosen = next(item for item in barbers if item["full_name"] == "Marco Ferreira")

    # 3. Step 3: the customer picks a date and receives free times.
    availability = api_client.get(
        f"/api/v1/barbers/{chosen['id']}/availability/",
        {"service": service["id"], "date": booking_day.isoformat()},
    ).json()
    slot = next(item for item in availability["slots"] if item["time"] == "11:00")

    # 4–5. Customer details and confirmation.
    payload = {
        "service": service["id"],
        "barber": chosen["id"],
        "start": slot["start"],
        "customer_name": "Sofie Claes",
        "customer_email": "sofie.claes@example.com",
        "customer_phone": "+32 478 55 66 77",
        "notes": "",
        "accept_policy": True,
        "idempotency_key": str(uuid.uuid4()),
    }
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post("/api/v1/appointments/", payload, format="json")
    assert response.status_code == 201
    confirmation = response.json()

    # 6. Confirmation details, email and persistence.
    assert confirmation["start"] == slot["start"]
    assert confirmation["price"] == service["price"]
    assert confirmation["barber"]["full_name"] == "Marco Ferreira"
    assert len(mail.outbox) == 1 and confirmation["reference"] in mail.outbox[0].body
    appointment = Appointment.objects.get(reference=confirmation["reference"])
    assert appointment.confirmation_email_status == EmailStatus.SENT

    # The slot is no longer offered for that barber, but still for "any barber".
    again = api_client.get(
        f"/api/v1/barbers/{chosen['id']}/availability/",
        {"service": service["id"], "date": booking_day.isoformat()},
    ).json()
    assert "11:00" not in [item["time"] for item in again["slots"]]
    merged = api_client.get(
        "/api/v1/availability/", {"service": service["id"], "date": booking_day.isoformat()}
    ).json()
    eleven = next(item for item in merged["slots"] if item["time"] == "11:00")
    assert eleven["barber_ids"] == [second_barber.pk]

    # A second customer racing for the same barber and time is turned away cleanly.
    rival = {**payload, "customer_email": "rival@example.com", "idempotency_key": str(uuid.uuid4())}
    conflict = api_client.post("/api/v1/appointments/", rival, format="json")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "slot_unavailable"
