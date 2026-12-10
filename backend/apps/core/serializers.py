from rest_framework import serializers

from .models import BusinessSettings, OpeningHours


class OpeningHoursSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source="get_day_of_week_display", read_only=True)
    open_time = serializers.TimeField(format="%H:%M", allow_null=True)
    close_time = serializers.TimeField(format="%H:%M", allow_null=True)

    class Meta:
        model = OpeningHours
        fields = ["day_of_week", "day_name", "is_closed", "open_time", "close_time"]


class BusinessSettingsSerializer(serializers.ModelSerializer):
    full_address = serializers.CharField(read_only=True)
    opening_hours = serializers.SerializerMethodField()
    social_links = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()

    class Meta:
        model = BusinessSettings
        fields = [
            "name",
            "tagline",
            "address_line",
            "postal_code",
            "city",
            "country",
            "full_address",
            "maps_url",
            "email",
            "phone",
            "timezone",
            "currency",
            "social_links",
            "opening_hours",
            "cancellation_policy",
            "cancellation_notice_hours",
            "slot_interval_minutes",
            "booking_window_days",
            "min_booking_notice_minutes",
            "data_retention_days",
        ]

    def get_opening_hours(self, obj: BusinessSettings):
        """Always return all seven days, Monday first; missing days are closed."""
        configured = {entry.day_of_week: entry for entry in obj.opening_hours.all()}
        result = []
        for day in range(7):
            entry = configured.get(day)
            if entry is None:
                entry = OpeningHours(day_of_week=day, is_closed=True)
            result.append(OpeningHoursSerializer(entry).data)
        return result

    def get_social_links(self, obj: BusinessSettings):
        links = {
            "instagram": obj.instagram_url,
            "facebook": obj.facebook_url,
            "tiktok": obj.tiktok_url,
        }
        return {name: url for name, url in links.items() if url}

    def get_currency(self, obj) -> str:
        return "EUR"
