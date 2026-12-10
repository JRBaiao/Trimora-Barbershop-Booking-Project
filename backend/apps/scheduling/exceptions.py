from rest_framework import status

from apps.core.exceptions import DomainError


class BookingError(DomainError):
    """The request is not a valid booking (wrong service, past time, …)."""

    code = "invalid_booking"
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "This appointment cannot be booked."


class SlotUnavailable(DomainError):
    """The time is (no longer) free. Clients should refresh availability."""

    code = "slot_unavailable"
    status_code = status.HTTP_409_CONFLICT
    default_message = (
        "Sorry, this time slot is no longer available. Please choose another time."
    )


class DuplicateBooking(DomainError):
    code = "duplicate_booking"
    status_code = status.HTTP_409_CONFLICT
    default_message = "You already have an appointment at this time."


class InvalidStatusTransition(DomainError):
    code = "invalid_status_transition"
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "This status change is not allowed."
