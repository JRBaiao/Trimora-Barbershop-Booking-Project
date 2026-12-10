"""Customer accounts: sign-up, log-in, CSRF, own bookings, password reset,
editing details, changing the password and deleting the account."""

from __future__ import annotations

import re
from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import CustomerProfile
from apps.scheduling.models import Appointment, AppointmentStatus
from apps.scheduling.privacy import anonymize_appointments

from .conftest import at, make_appointment

pytestmark = pytest.mark.django_db
User = get_user_model()

BASE = "/api/v1/account"
PASSWORD = "a-Strong-passw0rd!"
BOOK = "/api/v1/appointments/"


def make_customer(email="jan.peeters@example.com", password=PASSWORD, name=("Jan", "Peeters")):
    user = User.objects.create_user(
        username=email, email=email, password=password, first_name=name[0], last_name=name[1]
    )
    CustomerProfile.objects.create(user=user, phone="+32 470 12 34 56", privacy_accepted_at=timezone.now())
    return user


@pytest.fixture
def customer(db):
    return make_customer()


@pytest.fixture
def csrf_client() -> APIClient:
    """A client that, like a browser, must send the CSRF token."""
    return APIClient(enforce_csrf_checks=True)


def csrf_token(client) -> str:
    return client.get(f"{BASE}/csrf/").json()["csrf_token"]


def signup_payload(**overrides):
    payload = {
        "name": "  Jan   Peeters ",
        "email": "Jan.Peeters@Example.com",
        "phone": "+32 470 12 34 56",
        "password": PASSWORD,
        "accept_privacy": True,
    }
    payload.update(overrides)
    return payload


def login(client, email="jan.peeters@example.com", password=PASSWORD, **extra):
    return client.post(f"{BASE}/login/", {"email": email, "password": password}, format="json", **extra)


# ------------------------------------------------------------------ session
def test_anonymous_session_sets_no_cookies(api_client):
    response = api_client.get(f"{BASE}/session/")
    assert response.status_code == 200
    assert response.json() == {"customer": None, "csrf_token": None}
    assert not response.cookies
    assert "no-store" in response["Cache-Control"]


def test_staff_admin_session_is_not_a_customer_session(admin_client):
    body = admin_client.get(f"{BASE}/session/").json()
    assert body["customer"] is None


# ------------------------------------------------------------------ sign-up
def test_sign_up_creates_a_customer_account_and_logs_in(api_client):
    response = api_client.post(f"{BASE}/register/", signup_payload(), format="json")
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["customer"] == {"name": "Jan Peeters", "email": "jan.peeters@example.com", "phone": "+32 470 12 34 56"}
    assert body["csrf_token"]

    user = User.objects.get(username="jan.peeters@example.com")
    assert (user.first_name, user.last_name, user.email) == ("Jan", "Peeters", "jan.peeters@example.com")
    assert not user.is_staff and not user.is_superuser
    assert user.check_password(PASSWORD)
    assert user.customer_profile.privacy_accepted_at is not None

    assert api_client.get(f"{BASE}/session/").json()["customer"]["email"] == "jan.peeters@example.com"
    # Customers stay logged in for weeks, not for a working day like staff.
    assert api_client.session.get_expiry_age() == 30 * 24 * 60 * 60


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("password", "short-pw"),  # under 12 characters
        ("password", "123456789012345"),  # all digits
        ("password", "password123456"),  # common
        ("password", "jan.peeters@example"),  # too close to the email
        ("accept_privacy", False),
        ("phone", "call me"),
        ("name", "J"),
        ("email", "not-an-email"),
    ],
)
def test_sign_up_validation(api_client, field, value):
    response = api_client.post(f"{BASE}/register/", signup_payload(**{field: value}), format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert field in response.json()["error"]["fields"]
    assert not User.objects.exists()


def test_sign_up_refuses_an_email_that_already_has_an_account(api_client, customer):
    response = api_client.post(f"{BASE}/register/", signup_payload(email="JAN.PEETERS@example.com"), format="json")
    assert response.status_code == 400
    assert "already exists" in response.json()["error"]["fields"]["email"][0]
    assert User.objects.count() == 1


# ------------------------------------------------------------------- log-in
def test_log_in_and_out(api_client, customer):
    response = login(api_client, email="  JAN.Peeters@example.com ")
    assert response.status_code == 200, response.json()
    assert response.json()["customer"]["name"] == "Jan Peeters"
    assert response.json()["csrf_token"]

    response = api_client.post(f"{BASE}/logout/", format="json")
    assert response.status_code == 200
    assert response.json()["customer"] is None
    assert api_client.get(f"{BASE}/session/").json()["customer"] is None


@pytest.mark.parametrize(("email", "password"), [("jan.peeters@example.com", "wrong-password!"), ("nobody@example.com", PASSWORD)])
def test_wrong_credentials_get_one_generic_message(api_client, customer, email, password):
    response = login(api_client, email=email, password=password)
    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "invalid_credentials",
        "message": "The email address or password is incorrect.",
        "fields": {},
    }


def test_staff_accounts_cannot_log_in_on_the_website(api_client, db):
    User.objects.create_superuser("owner@trimora.test", "owner@trimora.test", PASSWORD)
    response = login(api_client, email="owner@trimora.test")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_inactive_customers_cannot_log_in(api_client, customer):
    customer.is_active = False
    customer.save()
    assert login(api_client).json()["error"]["code"] == "invalid_credentials"


@override_settings(CUSTOMER_LOGIN_MAX_ATTEMPTS=3)
def test_log_in_locks_after_repeated_failures(api_client, customer):
    for _ in range(3):
        assert login(api_client, password="wrong-password!").status_code == 400
    response = login(api_client)  # even the right password is refused for now
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "login_locked"


@override_settings(CUSTOMER_LOGIN_MAX_ATTEMPTS=3)
def test_customer_lockout_does_not_lock_the_admin(api_client, client, customer, superuser):
    for _ in range(3):
        login(api_client, password="wrong-password!")
    response = client.post("/admin/login/", {"username": "owner", "password": "a-Strong-passw0rd!", "next": "/admin/"})
    assert response.status_code == 302


def test_logging_out_on_the_website_keeps_an_admin_session(admin_client):
    admin_client.post(f"{BASE}/logout/", content_type="application/json")
    assert admin_client.get("/admin/").status_code == 200


# --------------------------------------------------------------------- CSRF
def test_log_in_requires_a_csrf_token(csrf_client, customer):
    response = login(csrf_client)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"

    response = login(csrf_client, HTTP_X_CSRFTOKEN=csrf_token(csrf_client))
    assert response.status_code == 200


def test_sign_up_requires_a_csrf_token(csrf_client):
    response = csrf_client.post(f"{BASE}/register/", signup_payload(), format="json")
    assert response.status_code == 403
    assert not User.objects.exists()


def test_signed_in_bookings_require_the_csrf_token(csrf_client, customer, booking_payload):
    token = login(csrf_client, HTTP_X_CSRFTOKEN=csrf_token(csrf_client)).json()["csrf_token"]

    response = csrf_client.post(BOOK, booking_payload, format="json")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"

    response = csrf_client.post(BOOK, booking_payload, format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 201, response.json()


def test_guest_bookings_still_need_no_csrf_token(csrf_client, booking_payload):
    assert csrf_client.post(BOOK, booking_payload, format="json").status_code == 201


# --------------------------------------------------------------- bookings
def test_bookings_made_while_logged_in_join_the_account(api_client, customer, booking_payload):
    api_client.force_login(customer)
    reference = api_client.post(BOOK, booking_payload, format="json").json()["reference"]
    assert Appointment.objects.get(reference=reference).customer == customer


def test_guest_and_staff_bookings_join_no_account(api_client, admin_client, booking_payload, booking_day):
    guest = api_client.post(BOOK, booking_payload, format="json").json()["reference"]
    booking_payload.update(start=at(booking_day, "11:00").isoformat(), idempotency_key=None)
    staff = admin_client.post(BOOK, booking_payload, content_type="application/json").json()["reference"]
    assert Appointment.objects.get(reference=guest).customer is None
    assert Appointment.objects.get(reference=staff).customer is None


def test_my_appointments_requires_login(api_client):
    response = api_client.get(f"{BASE}/appointments/")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_authenticated"


def test_my_appointments_lists_only_my_own(api_client, customer, barber, haircut, booking_day):
    now = timezone.now()
    later = make_appointment(barber, haircut, at(booking_day, "15:00"), customer=customer)
    sooner = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer)
    cancelled = make_appointment(
        barber, haircut, at(booking_day, "11:00"), customer=customer, status=AppointmentStatus.CANCELLED
    )
    done = make_appointment(
        barber, haircut, now - timedelta(days=7), customer=customer, status=AppointmentStatus.COMPLETED
    )
    someone_else = make_appointment(barber, haircut, at(booking_day, "16:00"), customer=make_customer("eve@example.com"))
    same_email_guest = make_appointment(barber, haircut, at(booking_day, "17:00"), email="jan.peeters@example.com")

    api_client.force_login(customer)
    response = api_client.get(f"{BASE}/appointments/")
    assert response.status_code == 200
    body = response.json()
    assert [item["reference"] for item in body["upcoming"]] == [sooner.reference, later.reference]
    assert [item["reference"] for item in body["past"]] == [cancelled.reference, done.reference]
    assert body["upcoming"][0]["service"]["name"] == "Classic Haircut"
    assert body["upcoming"][0]["start"] == at(booking_day, "10:00").isoformat()
    text = response.content.decode()
    # Matching the email is not enough: only bookings made from the account are shown.
    assert someone_else.reference not in text and same_email_guest.reference not in text


def test_anonymising_appointments_unlinks_the_account(customer, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer)
    anonymize_appointments(Appointment.objects.filter(pk=appointment.pk))
    appointment.refresh_from_db()
    assert appointment.customer is None


def test_retention_deletes_customer_accounts_nobody_uses(business, barber, haircut, booking_day, superuser):
    business.data_retention_days = 365
    business.save()
    long_ago = timezone.now() - timedelta(days=400)

    unused = make_customer("unused@example.com")
    never_logged_in = make_customer("never@example.com")
    with_upcoming_visit = make_customer("upcoming@example.com")
    active = make_customer("active@example.com")
    User.objects.filter(pk__in=[unused.pk, with_upcoming_visit.pk]).update(last_login=long_ago, date_joined=long_ago)
    User.objects.filter(pk=never_logged_in.pk).update(last_login=None, date_joined=long_ago)
    User.objects.filter(pk=active.pk).update(last_login=timezone.now() - timedelta(days=30), date_joined=long_ago)
    User.objects.filter(pk=superuser.pk).update(last_login=long_ago, date_joined=long_ago)
    make_appointment(barber, haircut, at(booking_day, "10:00"), customer=with_upcoming_visit)
    past_visit = make_appointment(barber, haircut, timezone.now() - timedelta(days=100), customer=unused,
                                  status=AppointmentStatus.COMPLETED)

    out = StringIO()
    call_command("purge_customer_data", "--dry-run", stdout=out)
    assert "2 customer account(s)" in out.getvalue()
    assert User.objects.count() == 5

    call_command("purge_customer_data", stdout=StringIO())
    remaining = set(User.objects.values_list("username", flat=True))
    assert remaining == {"upcoming@example.com", "active@example.com", "owner"}
    past_visit.refresh_from_db()
    assert past_visit.customer is None


# ------------------------------------------------- editing one's own details
def profile(client, **overrides):
    payload = {"name": "Jan Peeters", "email": "jan.peeters@example.com", "phone": "+32 470 12 34 56"}
    payload.update(overrides)
    return client.put(f"{BASE}/profile/", payload, format="json")


def test_customers_change_their_name_and_phone(api_client, customer, barber, haircut, booking_day):
    booked = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer,
                              customer_name="Jan Peeters", email="jan.peeters@example.com")
    api_client.force_login(customer)
    response = profile(api_client, name="Jan  Peeters-Smit", phone="+32 470 00 11 22")
    assert response.status_code == 200, response.json()
    assert response.json()["customer"] == {
        "name": "Jan Peeters-Smit", "email": "jan.peeters@example.com", "phone": "+32 470 00 11 22",
    }
    assert "no-store" in response["Cache-Control"]
    customer.refresh_from_db()
    assert (customer.first_name, customer.last_name) == ("Jan", "Peeters-Smit")
    assert customer.customer_profile.phone == "+32 470 00 11 22"
    # Bookings already made keep the details given at the time.
    booked.refresh_from_db()
    assert booked.customer_name == "Jan Peeters"


def test_changing_the_email_needs_the_current_password(api_client, customer):
    api_client.force_login(customer)

    missing = profile(api_client, email="new@example.com")
    assert missing.status_code == 400
    assert missing.json()["error"]["fields"]["current_password"] == [
        "Enter your current password to change your email address."
    ]
    wrong = profile(api_client, email="new@example.com", current_password="not-my-password")
    assert wrong.json()["error"]["fields"]["current_password"] == ["Your password is incorrect."]
    customer.refresh_from_db()
    assert customer.email == "jan.peeters@example.com"

    response = profile(api_client, email=" New@Example.com ", current_password=PASSWORD)
    assert response.status_code == 200, response.json()
    customer.refresh_from_db()
    assert customer.email == customer.username == "new@example.com"
    # Still logged in, and the new address is the log-in from now on.
    assert api_client.get(f"{BASE}/session/").json()["customer"]["email"] == "new@example.com"
    api_client.post(f"{BASE}/logout/", format="json")
    assert login(api_client, email="new@example.com").status_code == 200
    api_client.post(f"{BASE}/logout/", format="json")
    assert login(api_client, email="jan.peeters@example.com").status_code == 400


def test_an_email_used_by_another_account_cannot_be_taken(api_client, customer):
    make_customer("eve@example.com")
    api_client.force_login(customer)
    response = profile(api_client, email="EVE@example.com", current_password=PASSWORD)
    assert response.status_code == 400
    assert response.json()["error"]["fields"]["email"] == ["Another account already uses this email address."]


@pytest.mark.parametrize(("field", "value"), [("name", "J"), ("phone", "call me"), ("email", "nope")])
def test_profile_validation(api_client, customer, field, value):
    api_client.force_login(customer)
    response = profile(api_client, **{field: value})
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]


@override_settings(CUSTOMER_LOGIN_MAX_ATTEMPTS=3)
def test_password_guesses_on_the_account_page_count_towards_the_lockout(api_client, customer):
    api_client.force_login(customer)
    for _ in range(3):
        profile(api_client, email="new@example.com", current_password="guess-123456")
    response = profile(api_client, email="new@example.com", current_password=PASSWORD)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "login_locked"


def test_editing_details_requires_a_customer_login(api_client, admin_client, customer):
    assert profile(api_client).status_code == 403
    response = admin_client.put(f"{BASE}/profile/", {"name": "x"}, content_type="application/json")
    assert response.status_code == 403


def test_editing_details_requires_the_csrf_token(csrf_client, customer):
    token = login(csrf_client, HTTP_X_CSRFTOKEN=csrf_token(csrf_client)).json()["csrf_token"]
    assert profile(csrf_client, phone="+32 470 00 11 22").json()["error"]["code"] == "csrf_failed"
    response = csrf_client.put(
        f"{BASE}/profile/",
        {"name": "Jan Peeters", "email": "jan.peeters@example.com", "phone": "+32 470 00 11 22"},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 200


# ---------------------------------------------------- changing the password
NEW_PASSWORD = "another-Strong-passw0rd"


def change_password(client, current=PASSWORD, new=NEW_PASSWORD, **extra):
    payload = {"current_password": current, "new_password": new}
    return client.post(f"{BASE}/password/", payload, format="json", **extra)


def test_customers_change_their_password(api_client, customer, business):
    other_device = APIClient()
    other_device.force_login(customer)
    # A reset link from before the change must stop working afterwards.
    api_client.post(f"{BASE}/password-reset/", {"email": "jan.peeters@example.com"}, format="json")
    uid, token = reset_link_parts(mail.outbox[0])
    api_client.force_login(customer)

    response = change_password(api_client)
    assert response.status_code == 200, response.json()
    assert response.json()["customer"]["email"] == "jan.peeters@example.com"
    assert response.json()["csrf_token"]
    assert "no-store" in response["Cache-Control"]
    customer.refresh_from_db()
    assert customer.check_password(NEW_PASSWORD)

    # This browser stays logged in; the account's other sessions are signed out.
    assert api_client.get(f"{BASE}/session/").json()["customer"] is not None
    assert other_device.get(f"{BASE}/session/").json()["customer"] is None
    old_link = api_client.post(f"{BASE}/password-reset/confirm/",
                               {"uid": uid, "token": token, "password": "a-third-Strong-passw0rd"}, format="json")
    assert old_link.json()["error"]["code"] == "invalid_reset_link"

    api_client.post(f"{BASE}/logout/", format="json")
    assert login(api_client).status_code == 400
    assert login(api_client, password=NEW_PASSWORD).status_code == 200


def test_changing_the_password_needs_the_current_one(api_client, customer):
    api_client.force_login(customer)
    response = change_password(api_client, current="not-my-password")
    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"current_password": ["Your password is incorrect."]}
    customer.refresh_from_db()
    assert customer.check_password(PASSWORD)
    assert api_client.get(f"{BASE}/session/").json()["customer"] is not None


@pytest.mark.parametrize(
    ("new", "message"),
    [
        ("short", "too short"),
        ("password123456", "too common"),
        ("839402758301847", "entirely numeric"),
        ("jan.peeters@example", "too similar"),
        (PASSWORD, "different from your current one"),
    ],
)
def test_new_passwords_follow_the_sign_up_rules(api_client, customer, new, message):
    api_client.force_login(customer)
    response = change_password(api_client, new=new)
    assert response.status_code == 400
    errors = response.json()["error"]["fields"]["new_password"]
    assert any(message in error for error in errors), errors
    customer.refresh_from_db()
    assert customer.check_password(PASSWORD)


@override_settings(CUSTOMER_LOGIN_MAX_ATTEMPTS=3)
def test_current_password_guesses_count_towards_the_lockout(api_client, customer):
    api_client.force_login(customer)
    for _ in range(3):
        change_password(api_client, current="guess-123456")
    response = change_password(api_client)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "login_locked"
    customer.refresh_from_db()
    assert customer.check_password(PASSWORD)


def test_changing_the_password_requires_a_customer_login_and_the_csrf_token(
    api_client, admin_client, csrf_client, customer, superuser
):
    assert change_password(api_client).status_code == 403
    # An admin session in the same browser can't change the admin's password here.
    response = admin_client.post(f"{BASE}/password/", {"current_password": "a-Strong-passw0rd!",
                                 "new_password": NEW_PASSWORD}, content_type="application/json")
    assert response.status_code == 403
    superuser.refresh_from_db()
    assert superuser.check_password("a-Strong-passw0rd!")

    token = login(csrf_client, HTTP_X_CSRFTOKEN=csrf_token(csrf_client)).json()["csrf_token"]
    assert change_password(csrf_client).json()["error"]["code"] == "csrf_failed"
    assert change_password(csrf_client, HTTP_X_CSRFTOKEN=token).status_code == 200


# ------------------------------------------------------ deleting the account
def delete_account(client, password=PASSWORD, **extra):
    return client.post(f"{BASE}/delete/", {"password": password}, format="json", **extra)


def test_customers_delete_their_own_account(api_client, customer, barber, haircut, booking_day):
    upcoming = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer,
                                customer_name="Jan Peeters", email="jan.peeters@example.com")
    api_client.force_login(customer)

    response = delete_account(api_client)
    assert response.status_code == 200, response.json()
    assert response.json()["customer"] is None
    assert not User.objects.filter(pk=customer.pk).exists()
    assert not CustomerProfile.objects.exists()
    # Logged out, and the login no longer works.
    assert api_client.get(f"{BASE}/session/").json()["customer"] is None
    assert login(api_client).json()["error"]["code"] == "invalid_credentials"
    # The appointment still stands, with the details given when booking.
    upcoming.refresh_from_db()
    assert upcoming.status == AppointmentStatus.CONFIRMED
    assert upcoming.customer is None
    assert (upcoming.customer_name, upcoming.customer_email) == ("Jan Peeters", "jan.peeters@example.com")
    # The address is free to sign up with again.
    response = api_client.post(f"{BASE}/register/", signup_payload(email="jan.peeters@example.com"), format="json")
    assert response.status_code == 201


def test_deleting_needs_the_right_password(api_client, customer):
    api_client.force_login(customer)
    response = delete_account(api_client, password="not-my-password")
    assert response.status_code == 400
    assert response.json()["error"]["fields"]["password"] == ["Your password is incorrect."]
    assert User.objects.filter(pk=customer.pk).exists()
    assert api_client.get(f"{BASE}/session/").json()["customer"] is not None


def test_deleting_requires_a_customer_login_and_the_csrf_token(api_client, admin_client, csrf_client, customer, superuser):
    assert delete_account(api_client).status_code == 403
    # An admin session in the same browser can't delete anything here.
    assert admin_client.post(f"{BASE}/delete/", {"password": "a-Strong-passw0rd!"},
                             content_type="application/json").status_code == 403
    assert User.objects.filter(pk=superuser.pk).exists()

    login(csrf_client, HTTP_X_CSRFTOKEN=csrf_token(csrf_client))
    assert delete_account(csrf_client).json()["error"]["code"] == "csrf_failed"
    assert User.objects.filter(pk=customer.pk).exists()


# ----------------------------------------------------------- password reset
def reset_link_parts(message) -> tuple[str, str]:
    match = re.search(r"http://testserver/account/reset-password#uid=([\w-]+)&token=([\w-]+)", message.body)
    assert match, message.body
    return match.group(1), match.group(2)


def test_password_reset_round_trip(api_client, customer, business):
    response = api_client.post(f"{BASE}/password-reset/", {"email": "Jan.Peeters@example.com"}, format="json")
    assert response.status_code == 200
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["jan.peeters@example.com"]
    assert "Reset your" in message.subject
    assert "1 hour" in message.body
    uid, token = reset_link_parts(message)

    new_password = "another-Strong-passw0rd"
    response = api_client.post(
        f"{BASE}/password-reset/confirm/", {"uid": uid, "token": token, "password": new_password}, format="json"
    )
    assert response.status_code == 200, response.json()
    assert response.json()["customer"]["email"] == "jan.peeters@example.com"
    customer.refresh_from_db()
    assert customer.check_password(new_password)

    # The link works only once.
    response = api_client.post(
        f"{BASE}/password-reset/confirm/", {"uid": uid, "token": token, "password": "yet-another-passw0rd"}, format="json"
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_reset_link"


def test_password_reset_does_not_reveal_who_has_an_account(api_client, customer, business, superuser):
    superuser.email = "owner@trimora.test"
    superuser.save()
    known = api_client.post(f"{BASE}/password-reset/", {"email": "jan.peeters@example.com"}, format="json")
    unknown = api_client.post(f"{BASE}/password-reset/", {"email": "nobody@example.com"}, format="json")
    staff = api_client.post(f"{BASE}/password-reset/", {"email": "owner@trimora.test"}, format="json")
    assert known.json() == unknown.json() == staff.json()
    # Only the customer gets an email: staff passwords are never reset from the website.
    assert [message.to for message in mail.outbox] == [["jan.peeters@example.com"]]


def test_password_reset_emails_are_rate_limited_per_address(api_client, customer, business):
    for _ in range(3):
        api_client.post(f"{BASE}/password-reset/", {"email": "jan.peeters@example.com"}, format="json")
    assert len(mail.outbox) == 1


def test_password_reset_rejects_bad_links_and_weak_passwords(api_client, customer, business):
    api_client.post(f"{BASE}/password-reset/", {"email": "jan.peeters@example.com"}, format="json")
    uid, token = reset_link_parts(mail.outbox[0])

    bad = api_client.post(f"{BASE}/password-reset/confirm/", {"uid": uid, "token": "nope", "password": "another-Strong-passw0rd"}, format="json")
    assert bad.json()["error"]["code"] == "invalid_reset_link"
    garbage = api_client.post(f"{BASE}/password-reset/confirm/", {"uid": "!!", "token": token, "password": "another-Strong-passw0rd"}, format="json")
    assert garbage.json()["error"]["code"] == "invalid_reset_link"
    weak = api_client.post(f"{BASE}/password-reset/confirm/", {"uid": uid, "token": token, "password": "short"}, format="json")
    assert weak.status_code == 400
    assert "password" in weak.json()["error"]["fields"]
    customer.refresh_from_db()
    assert customer.check_password(PASSWORD)


# -------------------------------------------------------------------- admin
def test_customer_accounts_in_the_admin(admin_client, customer, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer)
    profile = customer.customer_profile
    for url in [
        "/admin/accounts/customerprofile/",
        f"/admin/accounts/customerprofile/{profile.pk}/change/",
        f"/admin/scheduling/appointment/{appointment.pk}/change/",
    ]:
        assert admin_client.get(url).status_code == 200, url
    assert "jan.peeters@example.com" in admin_client.get("/admin/accounts/customerprofile/").content.decode()


def test_staff_correct_a_customers_details_in_the_admin(admin_client, customer, api_client):
    profile = customer.customer_profile
    url = f"/admin/accounts/customerprofile/{profile.pk}/change/"
    form = {"name": "Jan  Peeters-Smit", "email": "New.Address@Example.com", "phone": "+32 470 00 11 22", "_save": "Save"}
    response = admin_client.post(url, form)
    assert response.status_code == 302, response.context["adminform"].form.errors
    customer.refresh_from_db()
    assert (customer.first_name, customer.last_name) == ("Jan", "Peeters-Smit")
    assert customer.email == customer.username == "new.address@example.com"
    assert customer.customer_profile.phone == "+32 470 00 11 22"
    # The customer logs in with the new address.
    assert login(api_client, email="new.address@example.com").status_code == 200

    make_customer("taken@example.com")
    response = admin_client.post(url, {**form, "email": "TAKEN@example.com"})
    assert response.status_code == 200
    assert "Another account already uses this email address." in response.content.decode()


def test_deleting_an_account_in_the_admin_keeps_its_appointments(admin_client, customer, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"), customer=customer)
    profile = customer.customer_profile
    response = admin_client.post(f"/admin/accounts/customerprofile/{profile.pk}/delete/", {"post": "yes"})
    assert response.status_code == 302
    assert not User.objects.filter(pk=customer.pk).exists()
    appointment.refresh_from_db()
    assert appointment.customer is None
    assert appointment.customer_email == "someone@example.com"


# ---------------------------------------------------------------- demo data
def test_seed_demo_creates_a_demo_customer_in_development(settings):
    settings.DEBUG = True
    call_command("seed_demo", "--no-images", stdout=StringIO())
    user = User.objects.get(username="customer@trimora.example")
    assert user.check_password("trimora-dev-password")
    assert not user.is_staff
    mine = list(user.customer_appointments.order_by("start_time"))
    assert len(mine) == 4
    assert all(appointment.customer_email == "customer@trimora.example" for appointment in mine)
    # One person, one chair: never two of their appointments on the same day.
    assert len({timezone.localdate(appointment.start_time) for appointment in mine}) == 4

    # A reset deletes the appointments; the demo customer gets new ones.
    call_command("seed_demo", "--reset", "--no-images", stdout=StringIO())
    assert user.customer_appointments.count() == 4


def test_seed_demo_never_creates_a_demo_customer_outside_development(settings):
    settings.DEBUG = False
    call_command("seed_demo", "--no-images", stdout=StringIO())
    assert not CustomerProfile.objects.exists()
