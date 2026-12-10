"""Barber accounts: each barber signs in and sees only their own appointments."""

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.catalog.models import Barber
from apps.core.signals import BARBER_GROUP, FRONT_DESK_GROUP
from apps.scheduling.models import Appointment, AppointmentStatus

from .conftest import TZ, at, make_appointment

pytestmark = pytest.mark.django_db
CHANGELIST = "/admin/scheduling/appointment/"
MY_SCHEDULE = "/admin/scheduling/appointment/my-schedule/"


def staff_user(username: str, *groups: str):
    user = get_user_model().objects.create_user(username, password="a-Strong-passw0rd!", is_staff=True)
    for name in groups:
        user.groups.add(Group.objects.get(name=name))
    return user


@pytest.fixture
def marco_user(barber):
    user = staff_user("marco", BARBER_GROUP)
    barber.user = user
    barber.save()
    return user


@pytest.fixture
def marco_client(marco_user):
    # Its own client, so tests can compare it with admin_client side by side.
    client = Client()
    client.force_login(marco_user)
    return client


@pytest.fixture
def week(barber, second_barber, haircut, beard_trim, booking_day):
    """Marco has two customers on the booking day and one cancellation; Liam has one."""
    return {
        "first": make_appointment(barber, haircut, at(booking_day, "10:00"), customer_name="Jan Janssens",
                                  customer_notes="Short on the sides please."),
        "second": make_appointment(barber, beard_trim, at(booking_day, "14:30"), customer_name="Lucas Maes"),
        "cancelled": make_appointment(barber, haircut, at(booking_day, "16:00"), customer_name="Carl Cancelled",
                                      status=AppointmentStatus.CANCELLED),
        "liam": make_appointment(second_barber, haircut, at(booking_day, "11:00"), customer_name="Bob Peeters"),
    }


def listed(client, params=None) -> set[str]:
    response = client.get(CHANGELIST, params or {})
    assert response.status_code == 200
    return {row.customer_name for row in response.context["cl"].result_list}


# ------------------------------------------------------------------- the role
def test_barber_group_can_only_view_appointments():
    group = Group.objects.get(name=BARBER_GROUP)
    assert set(group.permissions.values_list("codename", flat=True)) == {"view_appointment"}


# ------------------------------------------------------ appointment list scope
def test_barber_sees_only_their_own_appointments(marco_client, week):
    assert listed(marco_client) == {"Jan Janssens", "Lucas Maes", "Carl Cancelled"}
    # Searching or filtering cannot reach another barber's customers.
    assert listed(marco_client, {"q": "Bob"}) == set()
    assert listed(marco_client, {"barber__id__exact": week["liam"].barber_id}) == set()


def test_barber_cannot_open_another_barbers_appointment(marco_client, week):
    response = marco_client.get(f"{CHANGELIST}{week['liam'].pk}/change/", follow=True)
    assert b"Bob Peeters" not in response.content
    own = marco_client.get(f"{CHANGELIST}{week['first'].pk}/change/")
    assert own.status_code == 200
    assert b"Jan Janssens" in own.content


def test_barber_list_hides_the_barber_and_email_columns(marco_client, week):
    response = marco_client.get(CHANGELIST)
    assert "barber" not in response.context["cl"].list_display
    assert "email_badge" not in response.context["cl"].list_display


def test_barber_cannot_add_change_or_delete(marco_client, week, haircut):
    assert marco_client.get(f"{CHANGELIST}add/").status_code == 403
    first = week["first"]
    response = marco_client.post(f"{CHANGELIST}{first.pk}/change/", {"status": AppointmentStatus.CANCELLED})
    assert response.status_code == 403
    first.refresh_from_db()
    assert first.status == AppointmentStatus.CONFIRMED
    assert marco_client.get("/admin/catalog/service/").status_code == 403
    assert marco_client.get("/admin/auth/user/").status_code == 403


def test_unlinked_barber_account_sees_nothing(client, week):
    client.force_login(staff_user("newbie", BARBER_GROUP))
    assert listed(client) == set()
    response = client.get(MY_SCHEDULE)
    assert response.status_code == 200
    assert b"isn't linked to a barber" in response.content


def test_front_desk_and_superusers_still_see_everyone(client, admin_client, week):
    everyone = {"Jan Janssens", "Lucas Maes", "Carl Cancelled", "Bob Peeters"}
    assert listed(admin_client) == everyone
    client.force_login(staff_user("desk", FRONT_DESK_GROUP))
    assert listed(client) == everyone


def test_barber_who_also_works_the_front_desk_sees_everyone(client, barber, week):
    user = staff_user("marco", BARBER_GROUP, FRONT_DESK_GROUP)
    barber.user = user
    barber.save()
    client.force_login(user)
    assert "Bob Peeters" in listed(client)


# ----------------------------------------------------------------- my schedule
def test_barber_is_taken_to_their_schedule_after_signing_in(marco_client, admin_client):
    response = marco_client.get("/admin/")
    assert response.status_code == 302
    assert response.url == MY_SCHEDULE
    assert admin_client.get("/admin/").status_code == 200


def test_my_schedule_lists_who_is_coming_and_when(marco_client, week, booking_day):
    response = marco_client.get(MY_SCHEDULE, {"from": booking_day.isoformat()})
    assert response.status_code == 200
    html = response.content.decode()

    day = next(d for d in response.context["days"] if d["date"] == booking_day)
    assert [a.customer_name for a in day["appointments"]] == ["Jan Janssens", "Lucas Maes"]
    assert response.context["total"] == 2

    # Shop-local times, service, duration, phone and notes.
    assert "10:00" in html and "10:30" in html
    assert "14:30" in html and "14:50" in html
    assert "Classic Haircut &middot; 30&nbsp;min" in html
    assert 'href="tel:+32470000000"' in html
    assert "Short on the sides please." in html
    assert booking_day.strftime("%A") in html
    # Not someone else's customers, and not cancelled bookings.
    assert "Bob Peeters" not in html
    assert "Carl Cancelled" not in html


def test_my_schedule_shows_a_week_from_today_by_default(marco_client, barber, haircut):
    today = timezone.localdate(timezone=TZ)
    response = marco_client.get(MY_SCHEDULE)
    days = [d["date"] for d in response.context["days"]]
    assert days == [today + timedelta(days=offset) for offset in range(7)]
    assert response.context["days"][0]["is_today"]
    assert response.context["next_from"] == (today + timedelta(days=7)).isoformat()
    assert response.context["previous_from"] == (today - timedelta(days=7)).isoformat()


def test_my_schedule_window_excludes_other_weeks(marco_client, week, booking_day):
    later = booking_day + timedelta(days=1)
    response = marco_client.get(MY_SCHEDULE, {"from": later.isoformat()})
    assert response.context["total"] == 0
    assert b"Jan Janssens" not in response.content


@pytest.mark.parametrize("value", ["", "yesterday", "2026-02-30", "9999-12-31", "0001-01-01"])
def test_my_schedule_ignores_bad_dates(marco_client, value):
    response = marco_client.get(MY_SCHEDULE, {"from": value})
    assert response.status_code == 200
    assert response.context["first_day"] == timezone.localdate(timezone=TZ)


def test_my_schedule_late_evening_appointment_stays_on_its_local_day(marco_client, barber, haircut, booking_day):
    # 23:30 in Brussels is already the next day in UTC: it must stay on the shop's day.
    late = Appointment.objects.create(
        customer_name="Night Owl", service=haircut, barber=barber,
        start_time=at(booking_day, "23:00"), end_time=at(booking_day, "23:30"),
        duration_minutes=30, price_at_booking=haircut.price,
    )
    response = marco_client.get(MY_SCHEDULE, {"from": booking_day.isoformat()})
    day = response.context["days"][0]
    assert [a.pk for a in day["appointments"]] == [late.pk]


def test_my_schedule_link_appears_for_linked_accounts_only(marco_client, admin_client, week):
    assert b'href="/admin/scheduling/appointment/my-schedule/"' in marco_client.get(CHANGELIST).content
    assert b'href="/admin/scheduling/appointment/my-schedule/"' not in admin_client.get(CHANGELIST).content


def test_my_schedule_requires_sign_in_and_view_permission(client, db):
    response = client.get(MY_SCHEDULE)
    assert response.status_code == 302
    assert response.url.startswith("/admin/login/")
    client.force_login(staff_user("intern"))
    assert client.get(MY_SCHEDULE).status_code == 403


# ------------------------------------------------------------------ demo data
def test_seed_demo_links_barber_logins_in_development(settings):
    settings.DEBUG = True
    out = StringIO()
    call_command("seed_demo", "--no-images", stdout=out)
    marco = Barber.objects.get(slug="marco-ferreira")
    assert marco.user.username == "marco"
    assert marco.user.is_staff and not marco.user.is_superuser
    assert marco.user.groups.filter(name=BARBER_GROUP).exists()
    assert marco.user.check_password("trimora-dev-password")
    assert Barber.objects.filter(user__isnull=False).count() == 4
    assert "marco" in out.getvalue()

    # Re-running (container restart) leaves accounts alone; a reset relinks them.
    marco.user.set_password("changed-by-marco-123")
    marco.user.save()
    call_command("seed_demo", stdout=StringIO())
    call_command("seed_demo", "--reset", "--no-images", stdout=StringIO())
    marco = Barber.objects.get(slug="marco-ferreira")
    assert marco.user.username == "marco"
    assert marco.user.check_password("changed-by-marco-123")


def test_seed_demo_links_logins_into_an_existing_database(settings):
    settings.DEBUG = False
    call_command("seed_demo", "--no-images", stdout=StringIO())
    assert not Barber.objects.filter(user__isnull=False).exists()
    settings.DEBUG = True
    call_command("seed_demo", stdout=StringIO())  # catalog exists: only the logins are added
    assert Barber.objects.filter(user__isnull=False).count() == 4


def test_seed_demo_never_creates_logins_outside_development(settings):
    settings.DEBUG = False
    call_command("seed_demo", "--no-images", stdout=StringIO())
    assert not get_user_model().objects.filter(username="marco").exists()
