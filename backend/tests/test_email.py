"""Confirmation emails: content, timing, failure handling and the Resend backend."""

import json
import logging
import uuid
from unittest import mock

import pytest
from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.test import override_settings

from apps.notifications.backends import ResendEmailBackend, ResendError
from apps.notifications.email import send_booking_confirmation
from apps.scheduling.booking import BookingRequest, create_booking
from apps.scheduling.models import Appointment, EmailStatus

from .conftest import at

pytestmark = pytest.mark.django_db
URL = "/api/v1/appointments/"


def test_confirmation_email_is_sent_after_booking(
    api_client, booking_payload, business, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(URL, booking_payload, format="json")
    assert response.status_code == 201
    reference = response.json()["reference"]

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["jan.janssens@example.com"]
    assert reference in message.subject
    assert message.reply_to == [business.email]
    text = message.body
    for expected in [
        "Hi Jan",
        reference,
        "Classic Haircut",
        "Marco Ferreira",
        "10:00 – 10:30",
        "€25.00",
        business.full_address,
        business.phone,
        business.email,
        "No online payment is required. You will pay directly at the barbershop after your appointment.",
        "To cancel or change your appointment",
    ]:
        assert expected in text, expected

    html, mimetype = message.alternatives[0]
    assert mimetype == "text/html"
    assert reference in html and "No online payment is required." in html

    appointment = Appointment.objects.get(reference=reference)
    assert appointment.confirmation_email_status == EmailStatus.SENT
    assert appointment.confirmation_email_sent_at is not None


def test_email_is_only_sent_once_the_booking_is_committed(barber, haircut, booking_day, django_capture_on_commit_callbacks):
    request = BookingRequest(
        service_id=haircut.pk, barber_id=barber.pk, start=at(booking_day, "10:00"),
        customer_name="Jan Janssens", customer_email="jan@example.com", customer_phone="+32 470 12 34 56",
    )
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        create_booking(request)
        assert mail.outbox == []
    assert len(callbacks) == 1


def test_no_email_when_the_transaction_rolls_back(barber, haircut, booking_day):
    request = BookingRequest(
        service_id=haircut.pk, barber_id=barber.pk, start=at(booking_day, "10:00"),
        customer_name="Jan Janssens", customer_email="jan@example.com", customer_phone="+32 470 12 34 56",
    )
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            create_booking(request)
            raise RuntimeError("something failed later in the request")
    assert mail.outbox == []
    assert Appointment.objects.count() == 0


def test_no_email_for_rejected_bookings(api_client, booking_payload, django_capture_on_commit_callbacks):
    booking_payload["start"] = booking_payload["start"].replace("10:00", "07:00")
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(URL, booking_payload, format="json")
    assert response.status_code == 409
    assert mail.outbox == []


@override_settings(EMAIL_BACKEND="tests.utils.ExplodingEmailBackend")
def test_email_failure_does_not_invalidate_the_booking(
    api_client, booking_payload, caplog, django_capture_on_commit_callbacks
):
    with caplog.at_level(logging.ERROR, logger="trimora.email"):
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(URL, booking_payload, format="json")

    assert response.status_code == 201
    appointment = Appointment.objects.get(reference=response.json()["reference"])
    assert appointment.status == "CONFIRMED"
    assert appointment.confirmation_email_status == EmailStatus.FAILED
    assert "Email provider unreachable" in appointment.confirmation_email_error
    assert any("Confirmation email FAILED" in record.getMessage() for record in caplog.records)


def test_resend_after_failure_records_success(api_client, booking_payload, django_capture_on_commit_callbacks):
    with override_settings(EMAIL_BACKEND="tests.utils.ExplodingEmailBackend"):
        with django_capture_on_commit_callbacks(execute=True):
            reference = api_client.post(URL, booking_payload, format="json").json()["reference"]
    appointment = Appointment.objects.get(reference=reference)
    assert send_booking_confirmation(appointment.pk) is True
    appointment.refresh_from_db()
    assert appointment.confirmation_email_status == EmailStatus.SENT
    assert appointment.confirmation_email_error == ""


def test_appointments_without_email_are_skipped(barber, haircut, booking_day):
    from .conftest import make_appointment

    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"), email="")
    assert send_booking_confirmation(appointment.pk) is False
    appointment.refresh_from_db()
    assert appointment.confirmation_email_status == EmailStatus.SKIPPED
    assert mail.outbox == []


# ------------------------------------------------------------ Resend backend
def _message():
    message = EmailMultiAlternatives(
        subject="Your Trimora appointment",
        body="Plain text body",
        from_email="Trimora <bookings@trimora.test>",
        to=["jan@example.com"],
        reply_to=["hello@trimora.test"],
        headers={"X-Entity-Ref-ID": "TRM-ABCDEFGH-1"},
    )
    message.attach_alternative("<p>HTML body</p>", "text/html")
    return message


def test_resend_backend_posts_to_the_api():
    response = mock.Mock(status_code=200)
    response.json.return_value = {"id": str(uuid.uuid4())}
    backend = ResendEmailBackend(api_key="re_test_key")
    with mock.patch("requests.Session.post", return_value=response) as post:
        assert backend.send_messages([_message()]) == 1

    url = post.call_args.args[0]
    payload = post.call_args.kwargs["json"]
    assert url == "https://api.resend.com/emails"
    assert payload == {
        "from": "Trimora <bookings@trimora.test>",
        "to": ["jan@example.com"],
        "subject": "Your Trimora appointment",
        "text": "Plain text body",
        "html": "<p>HTML body</p>",
        "reply_to": ["hello@trimora.test"],
    }
    assert post.call_args.kwargs["headers"] == {"Idempotency-Key": "TRM-ABCDEFGH-1"}
    assert post.call_args.kwargs["timeout"] == 10
    json.dumps(payload)  # serialisable


def test_resend_backend_sends_the_api_key_as_bearer_token():
    backend = ResendEmailBackend(api_key="re_test_key")
    backend.open()
    assert backend.session.headers["Authorization"] == "Bearer re_test_key"
    backend.close()


def test_resend_backend_raises_on_api_errors():
    response = mock.Mock(status_code=422, text='{"message":"Invalid `to` field"}')
    backend = ResendEmailBackend(api_key="re_test_key")
    with mock.patch("requests.Session.post", return_value=response):
        with pytest.raises(ResendError):
            backend.send_messages([_message()])
        assert ResendEmailBackend(api_key="re_test_key", fail_silently=True).send_messages([_message()]) == 0


def test_resend_backend_requires_an_api_key(settings):
    settings.RESEND_API_KEY = ""
    with pytest.raises(ImproperlyConfigured):
        ResendEmailBackend().send_messages([_message()])
