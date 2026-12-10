"""Booking service layer.

Every way of creating or changing an appointment (public API, Django admin,
management commands) goes through these functions, so the same scheduling
rules apply everywhere.

Concurrency strategy
--------------------
1. Inside a transaction, the candidate barber rows are locked with
   ``SELECT … FOR UPDATE`` (in primary-key order, to avoid deadlocks). Two
   requests for the same barber are therefore serialised, and the second one
   re-validates against the first one's committed appointment.
2. Availability is re-checked while holding the lock, immediately before the
   insert.
3. The PostgreSQL exclusion constraint ``appointment_no_overlap_per_barber`` is
   the last line of defence: even code that bypasses this module cannot create
   overlapping active appointments. Its violation is translated into a clean
   "slot unavailable" error.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from apps.catalog.models import Barber, Service
from apps.core.models import BusinessSettings

from .availability import day_bounds, validate_slot
from .exceptions import BookingError, DuplicateBooking, InvalidStatusTransition, SlotUnavailable
from .models import (
    BLOCKING_STATUSES,
    Appointment,
    AppointmentStatus,
    BookingSource,
    generate_reference,
)

logger = logging.getLogger("trimora.booking")

OVERLAP_CONSTRAINT = "appointment_no_overlap_per_barber"


@dataclass(frozen=True)
class BookingRequest:
    service_id: int
    start: datetime
    customer_name: str
    customer_email: str
    customer_phone: str
    barber_id: int | None = None
    notes: str = ""
    idempotency_key: uuid.UUID | None = None
    # The customer account the booking is made from, if they are logged in.
    customer_id: int | None = None


def _violated_constraint(exc: IntegrityError) -> str | None:
    diag = getattr(exc.__cause__, "diag", None)
    return getattr(diag, "constraint_name", None)


def _unique_reference() -> str:
    for _ in range(10):
        reference = generate_reference()
        if not Appointment.objects.filter(reference=reference).exists():
            return reference
    raise RuntimeError("Could not generate a unique booking reference.")  # pragma: no cover


def _replay(request: BookingRequest) -> Appointment | None:
    """Return the appointment already created for this idempotency key, if any."""
    if request.idempotency_key is None:
        return None
    existing = (
        Appointment.objects.select_related("service", "barber")
        .filter(idempotency_key=request.idempotency_key)
        .first()
    )
    if existing is None:
        return None
    same_request = (
        existing.customer_email.lower() == request.customer_email.lower()
        and existing.start_time == request.start
        and existing.service_id == request.service_id
    )
    if not same_request:
        raise DuplicateBooking(
            "This booking form was already submitted. Please refresh the page and try again.",
            code="idempotency_conflict",
        )
    return existing


def _choose_barber(
    candidates: list[Barber],
    service: Service,
    start: datetime,
    business: BusinessSettings,
    now: datetime,
) -> Barber:
    """For "any available barber": the least busy free barber that day."""
    day_start, day_end = day_bounds(start.astimezone(business.tzinfo).date(), business.tzinfo)
    load = dict(
        Appointment.objects.blocking()
        .filter(barber__in=candidates, start_time__gte=day_start, start_time__lt=day_end)
        .order_by()
        .values("barber")
        .annotate(total=Count("id"))
        .values_list("barber", "total")
    )
    ordered = sorted(candidates, key=lambda barber: (load.get(barber.pk, 0), barber.display_order, barber.pk))
    for barber in ordered:
        try:
            validate_slot(barber=barber, service=service, start=start, now=now, business=business)
            return barber
        except SlotUnavailable:
            continue
    raise SlotUnavailable(field="start")


def create_booking(request: BookingRequest, *, now: datetime | None = None) -> tuple[Appointment, bool]:
    """Create a public booking. Returns ``(appointment, created)``.

    ``created`` is False when the same request (same idempotency key) was
    already processed, e.g. after a double click or a network retry.
    """
    from apps.notifications.email import send_booking_confirmation

    now = now or timezone.now()
    existing = _replay(request)
    if existing is not None:
        return existing, False

    business = BusinessSettings.load()
    with transaction.atomic():
        service = Service.objects.active().filter(pk=request.service_id).first()
        if service is None:
            raise BookingError("This service is not available.", code="service_unavailable", field="service")

        offering = Barber.objects.active().filter(services=service)
        if request.barber_id is not None:
            offering = offering.filter(pk=request.barber_id)
        candidates = list(
            Barber.objects.select_for_update().filter(pk__in=offering.values("pk")).order_by("pk")
        )
        if not candidates:
            if request.barber_id is not None:
                raise BookingError(
                    "The selected barber does not offer this service.",
                    code="service_not_offered",
                    field="barber",
                )
            raise SlotUnavailable("No barber is currently available for this service.")

        # Re-check under the lock: a concurrent duplicate may have just committed.
        existing = _replay(request)
        if existing is not None:
            return existing, False

        end = request.start + timedelta(minutes=service.duration_minutes)
        if (
            Appointment.objects.blocking()
            .overlapping(request.start, end)
            .filter(customer_email__iexact=request.customer_email)
            .exists()
        ):
            raise DuplicateBooking()

        if request.barber_id is not None:
            barber = candidates[0]
            validate_slot(barber=barber, service=service, start=request.start, now=now, business=business)
        else:
            barber = _choose_barber(candidates, service, request.start, business, now)

        appointment = Appointment(
            reference=_unique_reference(),
            customer_name=request.customer_name,
            customer_email=request.customer_email,
            customer_phone=request.customer_phone,
            customer_notes=request.notes,
            customer_id=request.customer_id,
            service=service,
            barber=barber,
            start_time=request.start,
            end_time=end,
            duration_minutes=service.duration_minutes,
            price_at_booking=service.price,
            status=AppointmentStatus.CONFIRMED,
            source=BookingSource.ONLINE,
            policy_accepted_at=now,
            idempotency_key=request.idempotency_key,
        )
        try:
            with transaction.atomic():
                appointment.save(force_insert=True)
        except IntegrityError as exc:
            if _violated_constraint(exc) == OVERLAP_CONSTRAINT:
                raise SlotUnavailable(field="start") from exc
            raise

        # Only email once the appointment is durably committed.
        transaction.on_commit(partial(send_booking_confirmation, appointment.pk))

    logger.info("Booking %s created for barber %s at %s", appointment.reference, barber.pk, appointment.start_time)
    return appointment, True


# --------------------------------------------------------------------------- #
# Staff operations (Django admin)
# --------------------------------------------------------------------------- #
def _lock_barber(barber: Barber) -> None:
    Barber.objects.select_for_update().filter(pk=barber.pk).first()


def _ensure_no_overlap(appointment: Appointment, barber: Barber, start: datetime, end: datetime) -> None:
    clash = (
        Appointment.objects.blocking()
        .overlapping(start, end)
        .filter(barber=barber)
        .exclude(pk=appointment.pk)
        .exists()
    )
    if clash:
        raise SlotUnavailable(
            f"{barber.full_name} already has another appointment at this time.", field="start"
        )


def prepare_staff_change(
    appointment: Appointment,
    *,
    service: Service,
    barber: Barber,
    start: datetime,
    status: str,
    now: datetime | None = None,
) -> dict:
    """Validate an appointment created or edited by staff.

    Applies the same scheduling rules as public bookings whenever the change
    affects the schedule (new appointment, new time/barber/service, or a
    cancelled appointment being reinstated). Must be called inside a
    transaction (the admin wraps every change form in one): the barber row is
    locked until it commits.

    Returns the derived fields (end time, preserved duration and price).
    """
    now = now or timezone.now()
    is_new = appointment._state.adding
    original = None if is_new else Appointment.objects.get(pk=appointment.pk)

    service_changed = is_new or original.service_id != service.pk
    duration = service.duration_minutes if service_changed else original.duration_minutes
    price = service.price if service_changed else original.price_at_booking
    end = start + timedelta(minutes=duration)

    schedule_changed = service_changed or original.barber_id != barber.pk or original.start_time != start
    status_changed = is_new or original.status != status
    becoming_blocking = status in BLOCKING_STATUSES and (is_new or original.status not in BLOCKING_STATUSES)

    if status_changed and status in (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW) and start > now:
        raise InvalidStatusTransition(
            "An appointment can only be marked as completed or no-show once it has started.",
            field="status",
        )

    if status == AppointmentStatus.CONFIRMED and (schedule_changed or becoming_blocking):
        _lock_barber(barber)
        validate_slot(
            barber=barber,
            service=service,
            start=start,
            duration_minutes=duration,
            exclude_appointment_id=appointment.pk,
            now=now,
            enforce_booking_rules=False,
        )
    elif status == AppointmentStatus.COMPLETED and (schedule_changed or becoming_blocking):
        # Correcting a historical record: only the overlap rule applies.
        _lock_barber(barber)
        _ensure_no_overlap(appointment, barber, start, end)

    fields = {"duration_minutes": duration, "price_at_booking": price, "end_time": end}
    if status == AppointmentStatus.CANCELLED and (is_new or original.status != AppointmentStatus.CANCELLED):
        fields["cancelled_at"] = now
    elif status != AppointmentStatus.CANCELLED:
        fields["cancelled_at"] = None
    return fields


def cancel_appointment(appointment: Appointment, *, now: datetime | None = None) -> bool:
    """Cancel a confirmed appointment, freeing the time. Returns False if already cancelled."""
    if appointment.status == AppointmentStatus.CANCELLED:
        return False
    if appointment.status != AppointmentStatus.CONFIRMED:
        raise InvalidStatusTransition(
            f"{appointment.reference} is {appointment.get_status_display().lower()} and cannot be cancelled."
        )
    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancelled_at = now or timezone.now()
    appointment.save(update_fields=["status", "cancelled_at", "updated_at"])
    logger.info("Appointment %s cancelled", appointment.reference)
    return True


def _mark_past_status(appointment: Appointment, status: str, allowed_from: tuple[str, ...], now: datetime) -> bool:
    if appointment.status == status:
        return False
    if appointment.status not in allowed_from:
        raise InvalidStatusTransition(
            f"{appointment.reference} is {appointment.get_status_display().lower()} "
            f"and cannot be marked as {AppointmentStatus(status).label.lower()}."
        )
    if appointment.start_time > now:
        raise InvalidStatusTransition(
            f"{appointment.reference} has not started yet and cannot be marked as "
            f"{AppointmentStatus(status).label.lower()}."
        )
    with transaction.atomic():
        if status in BLOCKING_STATUSES and appointment.status not in BLOCKING_STATUSES:
            _lock_barber(appointment.barber)
            _ensure_no_overlap(appointment, appointment.barber, appointment.start_time, appointment.end_time)
        appointment.status = status
        appointment.save(update_fields=["status", "updated_at"])
    return True


def mark_completed(appointment: Appointment, *, now: datetime | None = None) -> bool:
    return _mark_past_status(
        appointment,
        AppointmentStatus.COMPLETED,
        (AppointmentStatus.CONFIRMED, AppointmentStatus.NO_SHOW),
        now or timezone.now(),
    )


def mark_no_show(appointment: Appointment, *, now: datetime | None = None) -> bool:
    return _mark_past_status(
        appointment,
        AppointmentStatus.NO_SHOW,
        (AppointmentStatus.CONFIRMED, AppointmentStatus.COMPLETED),
        now or timezone.now(),
    )


def reschedule_appointment(
    appointment: Appointment,
    *,
    start: datetime,
    barber: Barber | None = None,
    now: datetime | None = None,
) -> Appointment:
    """Move a confirmed appointment, keeping its original price and duration."""
    if appointment.status != AppointmentStatus.CONFIRMED:
        raise InvalidStatusTransition("Only confirmed appointments can be rescheduled.")
    barber = barber or appointment.barber
    with transaction.atomic():
        _lock_barber(barber)
        end = validate_slot(
            barber=barber,
            service=appointment.service,
            start=start,
            duration_minutes=appointment.duration_minutes,
            exclude_appointment_id=appointment.pk,
            now=now,
            enforce_booking_rules=False,
        )
        appointment.barber = barber
        appointment.start_time = start
        appointment.end_time = end
        try:
            with transaction.atomic():
                appointment.save(update_fields=["barber", "start_time", "end_time", "updated_at"])
        except IntegrityError as exc:
            if _violated_constraint(exc) == OVERLAP_CONSTRAINT:
                raise SlotUnavailable(field="start") from exc
            raise
    logger.info("Appointment %s rescheduled to %s with barber %s", appointment.reference, start, barber.pk)
    return appointment
