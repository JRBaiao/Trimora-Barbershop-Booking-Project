from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CustomerSessionAuthentication
from apps.accounts.models import is_customer
from apps.core.throttling import (
    AvailabilityRateThrottle,
    BookingBurstRateThrottle,
    BookingSustainedRateThrottle,
)
from apps.core.views import PublicAPIMixin

from .availability import get_available_slots
from .booking import BookingRequest, create_booking
from .serializers import (
    AppointmentConfirmationSerializer,
    AppointmentCreateSerializer,
    AvailabilityQuerySerializer,
    availability_payload,
)


class AvailabilityView(PublicAPIMixin, APIView):
    """Free start times: `?service=<id>&date=YYYY-MM-DD[&barber=<id>]`.

    Without `barber`, slots are merged across every barber offering the
    service ("any available barber").
    """

    throttle_classes = [AvailabilityRateThrottle]

    def get(self, request):
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        service = query.validated_data["service"]
        barber = query.validated_data["barber"]
        day = query.validated_data["date"]
        slots = get_available_slots(service=service, day=day, barber=barber)
        return Response(availability_payload(service=service, day=day, barber=barber, slots=slots))


class AppointmentCreateView(PublicAPIMixin, APIView):
    """Book an appointment. There is deliberately no public read endpoint:
    appointment details are only returned to the person who just booked.

    Booking needs no account. When a customer is logged in, the appointment is
    added to their account (and the CSRF token is checked); any other session,
    such as a staff login to the admin, is ignored.
    """

    authentication_classes = [CustomerSessionAuthentication]
    throttle_classes = [BookingBurstRateThrottle, BookingSustainedRateThrottle]

    def post(self, request):
        serializer = AppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        appointment, created = create_booking(
            BookingRequest(
                service_id=data["service"],
                barber_id=data["barber"],
                start=data["start"],
                customer_name=data["customer_name"],
                customer_email=data["customer_email"],
                customer_phone=data["customer_phone"],
                notes=data["notes"],
                idempotency_key=data["idempotency_key"],
                customer_id=request.user.pk if is_customer(request.user) else None,
            )
        )
        body = AppointmentConfirmationSerializer(appointment).data
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
