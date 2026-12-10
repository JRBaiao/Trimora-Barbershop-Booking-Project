from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from .models import BusinessSettings, OpeningHours


class OpeningHoursInline(admin.TabularInline):
    model = OpeningHours
    extra = 0
    max_num = 7
    fields = ["day_of_week", "is_closed", "open_time", "close_time"]
    ordering = ["day_of_week"]


@admin.register(BusinessSettings)
class BusinessSettingsAdmin(admin.ModelAdmin):
    inlines = [OpeningHoursInline]
    fieldsets = (
        ("Barbershop", {"fields": ("name", "tagline")}),
        ("Location", {"fields": ("address_line", "postal_code", "city", "country", "maps_url", "timezone")}),
        ("Contact", {"fields": ("email", "phone")}),
        ("Social media", {"fields": ("instagram_url", "facebook_url", "tiktok_url")}),
        (
            "Online booking rules",
            {
                "fields": (
                    "slot_interval_minutes",
                    "booking_window_days",
                    "min_booking_notice_minutes",
                    "cancellation_notice_hours",
                    "cancellation_policy",
                )
            },
        ),
        ("Privacy", {"fields": ("data_retention_days",)}),
    )

    def has_add_permission(self, request):
        return not BusinessSettings.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        """There is exactly one settings record: go straight to it."""
        obj = BusinessSettings.load()
        url = reverse(f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change", args=[obj.pk])
        return HttpResponseRedirect(url)
