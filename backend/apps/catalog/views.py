from django.db.models import Prefetch
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import BusinessSettings
from apps.core.throttling import AvailabilityRateThrottle
from apps.core.views import PublicAPIMixin
from apps.scheduling.availability import get_available_slots
from apps.scheduling.models import WorkingHours
from apps.scheduling.serializers import AvailabilityQuerySerializer, availability_payload

from .models import Barber, Service
from .serializers import BarberSerializer, ServiceSerializer


class ServiceViewSet(PublicAPIMixin, viewsets.ReadOnlyModelViewSet):
    """Active services, ordered as configured in the admin."""

    serializer_class = ServiceSerializer
    pagination_class = None

    def get_queryset(self):
        return Service.objects.active()


class BarberViewSet(PublicAPIMixin, viewsets.ReadOnlyModelViewSet):
    """Active barbers. Filter by `?service=<id>` to list who offers a service."""

    serializer_class = BarberSerializer
    pagination_class = None

    def get_queryset(self):
        queryset = Barber.objects.active().prefetch_related(
            Prefetch("services", queryset=Service.objects.active()),
            Prefetch("working_hours", queryset=WorkingHours.objects.filter(is_active=True)),
        )
        service_id = self.request.query_params.get("service")
        if service_id is not None and self.action == "list":
            field = serializers.IntegerField(min_value=1)
            try:
                service_id = field.run_validation(service_id)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"service": exc.detail}) from exc
            queryset = queryset.filter(services__id=service_id, services__is_active=True).distinct()
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        business = BusinessSettings.load()
        context["open_days"] = {
            entry.day_of_week for entry in business.opening_hours.all() if not entry.is_closed
        }
        return context

    @action(detail=True, methods=["get"], throttle_classes=[AvailabilityRateThrottle])
    def availability(self, request, pk=None):
        """Free start times for this barber: `?service=<id>&date=YYYY-MM-DD`."""
        barber = self.get_object()
        query = AvailabilityQuerySerializer(data=request.query_params, context={"barber": barber})
        query.is_valid(raise_exception=True)
        service = query.validated_data["service"]
        day = query.validated_data["date"]
        slots = get_available_slots(service=service, day=day, barber=barber)
        return Response(availability_payload(service=service, day=day, barber=barber, slots=slots))
