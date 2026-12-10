"""Django admin: permissions, scheduling validation, cancellation and rescheduling."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.utils import timezone

from apps.core.signals import FRONT_DESK_GROUP
from apps.scheduling import booking
from apps.scheduling.exceptions import InvalidStatusTransition, SlotUnavailable
from apps.scheduling.models import Appointment, AppointmentStatus, BlockedTimeSlot, BookingSource

from .conftest import TZ, at, make_appointment

pytestmark = pytest.mark.django_db
CHANGELIST = "/admin/scheduling/appointment/"
ADD = "/admin/scheduling/appointment/add/"


def change_url(appointment):
    return f"/admin/scheduling/appointment/{appointment.pk}/change/"


def form_data(service, barber, start, **overrides):
    local = start.astimezone(TZ)
    data = {
        "status": AppointmentStatus.CONFIRMED,
        "service": service.pk,
        "barber": barber.pk,
        "start_time_0": local.strftime("%Y-%m-%d"),
        "start_time_1": local.strftime("%H:%M"),
        "customer_name": "Walk-in Customer",
        "customer_email": "walkin@example.com",
        "customer_phone": "+32 470 99 88 77",
        "customer_notes": "",
        "_save": "Save",
    }
    data.update(overrides)
    return data


# ---------------------------------------------------------------- permissions
def test_anonymous_users_are_sent_to_login(client):
    response = client.get(CHANGELIST)
    assert response.status_code == 302
    assert response.url.startswith("/admin/login/")


def test_admin_uses_trimora_branding(client, db):
    # Guards the INSTALLED_APPS order: apps.core must override the admin's templates.
    response = client.get("/admin/login/")
    html = response.content.decode()
    assert "trimora/admin.css" in html
    assert "trimora/logo-mark-light.png" in html


def test_non_staff_users_cannot_access_admin(client, db):
    user = get_user_model().objects.create_user("customer", password="a-Strong-passw0rd!")
    client.force_login(user)
    response = client.get(CHANGELIST)
    assert response.status_code == 302
    assert response.url.startswith("/admin/login/")


def test_staff_without_permissions_are_forbidden(client, db):
    user = get_user_model().objects.create_user("intern", password="a-Strong-passw0rd!", is_staff=True)
    client.force_login(user)
    assert client.get(CHANGELIST).status_code == 403


def test_front_desk_group_can_manage_appointments_but_not_prices_or_users(client, haircut, db):
    user = get_user_model().objects.create_user("desk", password="a-Strong-passw0rd!", is_staff=True)
    user.groups.add(Group.objects.get(name=FRONT_DESK_GROUP))
    client.force_login(user)
    assert client.get(CHANGELIST).status_code == 200
    assert client.get(ADD).status_code == 200
    assert client.get("/admin/auth/user/").status_code == 403
    # Services are view-only for the front desk.
    response = client.post(
        f"/admin/catalog/service/{haircut.pk}/change/",
        {"name": "Free Haircut", "slug": "classic-haircut", "description": "x", "price": "0", "duration_minutes": 30},
    )
    assert response.status_code == 403
    haircut.refresh_from_db()
    assert haircut.price == 25


def test_admin_login_is_rate_limited(client, superuser):
    for _ in range(5):
        response = client.post("/admin/login/", {"username": "owner", "password": "wrong"})
        assert response.status_code == 200
    blocked = client.post("/admin/login/", {"username": "owner", "password": "a-Strong-passw0rd!"})
    assert blocked.status_code == 429
    assert b"Too many unsuccessful sign-in attempts" in blocked.content


def test_successful_login_resets_the_counter(client, superuser):
    for _ in range(3):
        client.post("/admin/login/", {"username": "owner", "password": "wrong"})
    response = client.post("/admin/login/", {"username": "owner", "password": "a-Strong-passw0rd!"})
    assert response.status_code == 302


def test_every_admin_page_renders(admin_client, barber, haircut, booking_day, business):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    for url in [
        "/admin/",
        CHANGELIST,
        ADD,
        change_url(appointment),
        "/admin/catalog/service/",
        f"/admin/catalog/service/{haircut.pk}/change/",
        "/admin/catalog/barber/",
        f"/admin/catalog/barber/{barber.pk}/change/",
        "/admin/scheduling/workinghours/",
        "/admin/scheduling/blockedtimeslot/",
        "/admin/scheduling/blockedtimeslot/add/",
        "/admin/scheduling/appointment/my-schedule/",
        f"/admin/core/businesssettings/{business.pk}/change/",
    ]:
        assert admin_client.get(url).status_code == 200, url
    # The settings changelist redirects to the single settings record.
    assert admin_client.get("/admin/core/businesssettings/").status_code == 302


# ------------------------------------------------------------- list & search
def test_search_and_filters(admin_client, barber, second_barber, haircut, booking_day):
    a = make_appointment(barber, haircut, at(booking_day, "10:00"), customer_name="Alice Martin", email="alice@example.com")
    b = make_appointment(second_barber, haircut, at(booking_day, "11:00"), customer_name="Bob Peeters", email="bob@example.com")
    make_appointment(barber, haircut, at(booking_day, "12:00") + timedelta(hours=2), status=AppointmentStatus.CANCELLED,
                     customer_name="Carl Cancelled")

    def listed(params):
        response = admin_client.get(CHANGELIST, params)
        assert response.status_code == 200
        return {row.reference for row in response.context["cl"].result_list}

    assert listed({"q": a.reference}) == {a.reference}
    assert listed({"q": "bob peeters"}) == {b.reference}
    assert listed({"barber__id__exact": second_barber.pk}) == {b.reference}
    assert len(listed({"status__exact": "CANCELLED"})) == 1
    assert listed({"when": "upcoming", "status__exact": "CONFIRMED"}) == {a.reference, b.reference}


# ------------------------------------------------------- create & reschedule
def test_staff_can_create_an_appointment(admin_client, barber, haircut, booking_day, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.post(ADD, form_data(haircut, barber, at(booking_day, "10:20"), notify_customer="on"))
    assert response.status_code == 302, response.context["adminform"].form.errors
    appointment = Appointment.objects.get()
    assert appointment.source == BookingSource.STAFF
    assert appointment.start_time == at(booking_day, "10:20")  # staff may use off-grid times
    assert appointment.end_time == at(booking_day, "10:50")
    assert appointment.price_at_booking == haircut.price
    assert appointment.duration_minutes == 30
    assert len(mail.outbox) == 1


def test_staff_cannot_double_book(admin_client, barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    response = admin_client.post(ADD, form_data(haircut, barber, at(booking_day, "10:15")))
    assert response.status_code == 200
    errors = response.context["adminform"].form.errors
    assert "no longer available" in str(errors["start_time"])
    assert Appointment.objects.count() == 1


@pytest.mark.parametrize("hhmm", ["07:00", "12:30", "17:45"])
def test_staff_cannot_book_outside_working_hours(admin_client, barber, haircut, booking_day, hhmm):
    response = admin_client.post(ADD, form_data(haircut, barber, at(booking_day, hhmm)))
    assert response.status_code == 200
    assert "working hours" in str(response.context["adminform"].form.errors["start_time"])


def test_staff_cannot_book_in_the_past(admin_client, barber, haircut):
    past = timezone.now() - timedelta(days=2)
    response = admin_client.post(ADD, form_data(haircut, barber, past))
    assert response.status_code == 200
    assert "past" in str(response.context["adminform"].form.errors["start_time"])


def test_staff_cannot_book_during_an_absence(admin_client, barber, haircut, booking_day):
    BlockedTimeSlot.objects.create(barber=barber, start_time=at(booking_day, "09:00"), end_time=at(booking_day, "18:00"))
    response = admin_client.post(ADD, form_data(haircut, barber, at(booking_day, "10:00")))
    assert response.status_code == 200
    assert Appointment.objects.count() == 0


def test_rescheduling_through_the_admin(admin_client, barber, second_barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    make_appointment(barber, haircut, at(booking_day, "14:00"), email="other@example.com")

    # Into a clash: rejected.
    response = admin_client.post(change_url(appointment), form_data(haircut, barber, at(booking_day, "14:15")))
    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.start_time == at(booking_day, "10:00")

    # To a free time with another barber: accepted, end recomputed, price kept.
    response = admin_client.post(change_url(appointment), form_data(haircut, second_barber, at(booking_day, "15:00")))
    assert response.status_code == 302
    appointment.refresh_from_db()
    assert appointment.barber == second_barber
    assert appointment.start_time == at(booking_day, "15:00")
    assert appointment.end_time == at(booking_day, "15:30")


def test_moving_within_its_own_slot_is_not_a_conflict(admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    response = admin_client.post(change_url(appointment), form_data(haircut, barber, at(booking_day, "10:15")))
    assert response.status_code == 302
    appointment.refresh_from_db()
    assert appointment.end_time == at(booking_day, "10:45")


def test_price_is_preserved_when_editing_other_details(admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    haircut.price = 99
    haircut.save()
    response = admin_client.post(
        change_url(appointment), form_data(haircut, barber, at(booking_day, "10:00"), customer_notes="Prefers scissors")
    )
    assert response.status_code == 302
    appointment.refresh_from_db()
    assert appointment.price_at_booking == 25
    assert appointment.customer_notes == "Prefers scissors"


def test_reinstating_a_cancelled_appointment_rechecks_availability(admin_client, barber, haircut, booking_day):
    cancelled = make_appointment(barber, haircut, at(booking_day, "10:00"), status=AppointmentStatus.CANCELLED)
    make_appointment(barber, haircut, at(booking_day, "10:00"), email="new@example.com")
    response = admin_client.post(change_url(cancelled), form_data(haircut, barber, at(booking_day, "10:00")))
    assert response.status_code == 200
    cancelled.refresh_from_db()
    assert cancelled.status == AppointmentStatus.CANCELLED


def test_cancelling_through_the_change_form(admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    response = admin_client.post(
        change_url(appointment), form_data(haircut, barber, at(booking_day, "10:00"), status="CANCELLED")
    )
    assert response.status_code == 302
    appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.CANCELLED
    assert appointment.cancelled_at is not None


def test_future_appointments_cannot_be_marked_completed_in_the_form(admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    response = admin_client.post(
        change_url(appointment), form_data(haircut, barber, at(booking_day, "10:00"), status="COMPLETED")
    )
    assert response.status_code == 200
    assert "once it has started" in str(response.context["adminform"].form.errors)


# --------------------------------------------------------------- bulk actions
def run_action(client, action, appointments):
    return client.post(
        CHANGELIST,
        {"action": action, "_selected_action": [appointment.pk for appointment in appointments]},
        follow=True,
    )


def test_cancel_action(admin_client, barber, haircut, booking_day):
    appointments = [
        make_appointment(barber, haircut, at(booking_day, "10:00")),
        make_appointment(barber, haircut, at(booking_day, "11:00")),
    ]
    run_action(admin_client, "action_cancel", appointments)
    assert set(Appointment.objects.values_list("status", flat=True)) == {AppointmentStatus.CANCELLED}


def test_complete_and_no_show_actions_only_apply_to_started_appointments(admin_client, barber, haircut, booking_day):
    past_start = timezone.now() - timedelta(days=1)
    past = make_appointment(barber, haircut, past_start)
    future = make_appointment(barber, haircut, at(booking_day, "10:00"))

    response = run_action(admin_client, "action_mark_completed", [past, future])
    past.refresh_from_db()
    future.refresh_from_db()
    assert past.status == AppointmentStatus.COMPLETED
    assert future.status == AppointmentStatus.CONFIRMED
    assert b"has not started yet" in response.content

    run_action(admin_client, "action_mark_no_show", [past])
    past.refresh_from_db()
    assert past.status == AppointmentStatus.NO_SHOW


def test_resend_confirmation_action(admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    run_action(admin_client, "action_resend_confirmation", [appointment])
    assert len(mail.outbox) == 1
    assert appointment.reference in mail.outbox[0].subject


def test_anonymize_action_is_superuser_only(client, admin_client, barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    run_action(admin_client, "action_anonymize", [appointment])
    appointment.refresh_from_db()
    assert appointment.customer_email == "" and appointment.anonymized_at is not None

    desk = get_user_model().objects.create_user("desk", password="a-Strong-passw0rd!", is_staff=True)
    desk.groups.add(Group.objects.get(name=FRONT_DESK_GROUP))
    client.force_login(desk)
    actions = client.get(CHANGELIST).context["action_form"].fields["action"].choices
    assert "action_anonymize" not in {value for value, _ in actions}


def test_blocking_time_over_existing_appointments_warns_staff(admin_client, barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    local = at(booking_day, "09:00")
    response = admin_client.post(
        "/admin/scheduling/blockedtimeslot/add/",
        {
            "barber": barber.pk,
            "kind": "ABSENCE",
            "start_time_0": local.strftime("%Y-%m-%d"),
            "start_time_1": "09:00",
            "end_time_0": local.strftime("%Y-%m-%d"),
            "end_time_1": "12:00",
            "reason": "Sick",
        },
        follow=True,
    )
    assert b"1 confirmed appointment(s) fall within this blocked time" in response.content


# ----------------------------------------------------- service-level helpers
def test_service_layer_reschedule_and_cancel(barber, second_barber, haircut, booking_day):
    appointment = make_appointment(barber, haircut, at(booking_day, "10:00"))
    blocker = make_appointment(second_barber, haircut, at(booking_day, "11:00"), email="b@example.com")

    with pytest.raises(SlotUnavailable):
        booking.reschedule_appointment(appointment, start=at(booking_day, "11:00"), barber=second_barber)
    booking.reschedule_appointment(appointment, start=at(booking_day, "11:00"))
    appointment.refresh_from_db()
    assert (appointment.barber, appointment.start_time) == (barber, at(booking_day, "11:00"))

    assert booking.cancel_appointment(blocker) is True
    assert booking.cancel_appointment(blocker) is False  # idempotent
    with pytest.raises(InvalidStatusTransition):
        booking.reschedule_appointment(blocker, start=at(booking_day, "15:00"))
