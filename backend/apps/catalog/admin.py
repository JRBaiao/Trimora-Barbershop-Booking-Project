from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from apps.scheduling.models import BlockedTimeSlot, WorkingHours

from .models import Barber, Service


def _thumbnail(file_field) -> str:
    if not file_field:
        return "—"
    return format_html('<img src="{}" class="trimora-thumb" alt="">', file_field.url)


class ActivationActionsMixin:
    @admin.action(description="Activate selected", permissions=["change"])
    def activate(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} item(s) activated.", messages.SUCCESS)

    @admin.action(description="Deactivate selected (hide from website)", permissions=["change"])
    def deactivate(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} item(s) deactivated.", messages.SUCCESS)


@admin.register(Service)
class ServiceAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ["thumbnail", "name", "price", "duration_minutes", "is_featured", "is_active", "display_order"]
    list_display_links = ["name"]
    list_editable = ["price", "duration_minutes", "is_featured", "is_active", "display_order"]
    list_filter = ["is_active", "is_featured"]
    search_fields = ["name", "description"]
    prepopulated_fields = {"slug": ["name"]}
    readonly_fields = ["image_preview", "created_at", "updated_at"]
    fields = [
        "name",
        "slug",
        "description",
        ("price", "duration_minutes"),
        "image",
        "image_preview",
        ("is_featured", "is_active", "display_order"),
        ("created_at", "updated_at"),
    ]
    actions = ["activate", "deactivate"]

    @admin.display(description="")
    def thumbnail(self, obj):
        return _thumbnail(obj.image)

    @admin.display(description="Preview")
    def image_preview(self, obj):
        return _thumbnail(obj.image)


class WorkingHoursInline(admin.TabularInline):
    model = WorkingHours
    extra = 0
    max_num = 7
    fields = ["day_of_week", "start_time", "end_time", "break_start", "break_end", "is_active"]
    ordering = ["day_of_week"]
    verbose_name_plural = "Weekly working hours"


class UpcomingBlockedTimeInline(admin.TabularInline):
    model = BlockedTimeSlot
    extra = 0
    fields = ["kind", "start_time", "end_time", "reason"]
    verbose_name_plural = "Upcoming absences & breaks"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(end_time__gte=timezone.now())


@admin.register(Barber)
class BarberAdmin(ActivationActionsMixin, admin.ModelAdmin):
    list_display = ["thumbnail", "full_name", "title", "years_experience", "service_count", "is_active", "display_order"]
    list_display_links = ["full_name"]
    list_editable = ["is_active", "display_order"]
    list_filter = ["is_active", "services"]
    search_fields = ["full_name", "title"]
    prepopulated_fields = {"slug": ["full_name"]}
    filter_horizontal = ["services"]
    readonly_fields = ["photo_preview", "created_at", "updated_at"]
    fields = [
        ("full_name", "slug"),
        ("title", "years_experience"),
        "bio",
        "specialties",
        "services",
        "photo",
        "photo_preview",
        ("is_active", "display_order"),
        "user",
        ("created_at", "updated_at"),
    ]
    inlines = [WorkingHoursInline, UpcomingBlockedTimeInline]
    actions = ["activate", "deactivate"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("services")

    @admin.display(description="")
    def thumbnail(self, obj):
        return _thumbnail(obj.photo)

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return _thumbnail(obj.photo)

    @admin.display(description="Services")
    def service_count(self, obj) -> int:
        return len(obj.services.all())
