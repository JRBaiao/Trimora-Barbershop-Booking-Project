from rest_framework import serializers

from .models import Barber, Service


class ServiceSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "price",
            "duration_minutes",
            "image_url",
            "is_featured",
        ]

    def get_image_url(self, obj: Service) -> str | None:
        return obj.image.url if obj.image else None


class ServiceSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["id", "name", "price", "duration_minutes"]


class BarberSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()
    working_days = serializers.SerializerMethodField()

    class Meta:
        model = Barber
        fields = [
            "id",
            "full_name",
            "slug",
            "title",
            "bio",
            "photo_url",
            "years_experience",
            "specialties",
            "services",
            "working_days",
        ]

    def get_photo_url(self, obj: Barber) -> str | None:
        return obj.photo.url if obj.photo else None

    def get_services(self, obj: Barber):
        # `services` is prefetched with active services only.
        return ServiceSummarySerializer(obj.services.all(), many=True).data

    def get_working_days(self, obj: Barber) -> list[int]:
        """Weekdays (0 = Monday) on which this barber can be booked."""
        open_days = self.context.get("open_days")
        days = sorted({wh.day_of_week for wh in obj.working_hours.all() if wh.is_active})
        if open_days is not None:
            days = [day for day in days if day in open_days]
        return days
