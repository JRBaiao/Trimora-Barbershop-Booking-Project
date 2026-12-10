"""Concurrent booking requests and the database-level overlap guarantee.

These tests use real transactions (``transaction=True``) and threads, each with
its own PostgreSQL connection, so row locks and the exclusion constraint are
exercised exactly as in production.
"""

from __future__ import annotations

import threading
from datetime import timedelta

import pytest
from django.db import IntegrityError, close_old_connections, connection, transaction

from apps.core.exceptions import DomainError
from apps.scheduling.booking import BookingRequest, create_booking
from apps.scheduling.exceptions import SlotUnavailable
from apps.scheduling.models import Appointment, AppointmentStatus

from .conftest import at, make_appointment

pytestmark = pytest.mark.django_db(transaction=True)


def run_concurrently(requests: list[BookingRequest]) -> list[str]:
    barrier = threading.Barrier(len(requests))
    results: list[str] = []
    lock = threading.Lock()

    def worker(request: BookingRequest):
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            appointment, _ = create_booking(request)
            outcome = f"ok:{appointment.barber_id}"
        except SlotUnavailable:
            outcome = "slot_unavailable"
        except DomainError as exc:
            outcome = exc.code
        finally:
            connection.close()
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(request,)) for request in requests]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results


def request_for(service, start, index: int, barber=None) -> BookingRequest:
    return BookingRequest(
        service_id=service.pk,
        barber_id=barber.pk if barber else None,
        start=start,
        customer_name=f"Customer {index}",
        customer_email=f"customer{index}@example.com",
        customer_phone="+32 470 12 34 56",
    )


def test_concurrent_requests_for_the_same_slot_book_it_exactly_once(barber, haircut, booking_day):
    start = at(booking_day, "10:00")
    results = run_concurrently([request_for(haircut, start, i, barber) for i in range(8)])
    assert len(results) == 8
    assert sum(result.startswith("ok") for result in results) == 1
    assert results.count("slot_unavailable") == 7
    assert Appointment.objects.filter(start_time=start).count() == 1


def test_concurrent_overlapping_requests_for_different_services(barber, haircut, premium, booking_day):
    requests = [
        request_for(haircut, at(booking_day, "10:00"), 1, barber),
        request_for(premium, at(booking_day, "09:30"), 2, barber),  # 09:30–11:00 overlaps
    ]
    results = run_concurrently(requests)
    assert sum(result.startswith("ok") for result in results) == 1
    assert Appointment.objects.count() == 1


def test_concurrent_any_barber_requests_fill_each_chair_once(barber, second_barber, haircut, booking_day):
    start = at(booking_day, "10:00")
    results = run_concurrently([request_for(haircut, start, i) for i in range(5)])
    successes = sorted(result for result in results if result.startswith("ok"))
    assert successes == sorted([f"ok:{barber.pk}", f"ok:{second_barber.pk}"])
    assert results.count("slot_unavailable") == 3


def test_exclusion_constraint_rejects_overlaps_written_directly(barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    with pytest.raises(IntegrityError) as exc:
        with transaction.atomic():
            make_appointment(barber, haircut, at(booking_day, "10:15"))
    assert "appointment_no_overlap_per_barber" in str(exc.value)


def test_exclusion_constraint_allows_back_to_back_and_inactive_overlaps(barber, second_barber, haircut, booking_day):
    make_appointment(barber, haircut, at(booking_day, "10:00"))
    make_appointment(barber, haircut, at(booking_day, "10:30"))  # touching, not overlapping
    make_appointment(second_barber, haircut, at(booking_day, "10:00"))  # another barber
    make_appointment(barber, haircut, at(booking_day, "10:00"), status=AppointmentStatus.CANCELLED)
    make_appointment(barber, haircut, at(booking_day, "10:00"), status=AppointmentStatus.NO_SHOW)
    assert Appointment.objects.count() == 5


def test_reactivating_a_cancelled_appointment_cannot_create_an_overlap(barber, haircut, booking_day):
    cancelled = make_appointment(barber, haircut, at(booking_day, "10:00"), status=AppointmentStatus.CANCELLED)
    make_appointment(barber, haircut, at(booking_day, "10:00") + timedelta(minutes=15))
    cancelled.status = AppointmentStatus.CONFIRMED
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            cancelled.save()
