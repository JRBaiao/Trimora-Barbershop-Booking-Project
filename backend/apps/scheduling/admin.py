from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.template.response import TemplateResponse
from django.urls import path
from django.utils import timezone
from django.utils.html import format_html

from apps.catalog.models import Barber, Service
from apps.core.exceptions import DomainError
from apps.core.validators import validate_phone_number

from . import booking
from .models import Appointment, AppointmentStatus, BlockedTimeSlot, BookingSource, EmailStatus, WorkingHours
from .privacy import anonymize_appointments
from .staff import barber_for, own_schedule_only

SCHEDULE_DAYS = 7


def _badge(value: str, label: str) -> str:
    return format_html('<span class="trimora-badge trimora-badge--{}">{}</span>', value.lower(), label)


class AppointmentAdminForm(forms.ModelForm):
    notify_customer = forms.BooleanField(
        required=False,
        label="Email the customer",
        help_text="Send the confirmation email (with the updated details when editing).",
    )

    class Meta:
        model = Appointment
        fields = [
            "status",
            "service",
            "barber",
            "start_time",
            "customer_name",
            "customer_email",
            "customer_phone",
            "customer_notes",
        ]
        help_texts = {
            "start_time": "Shop local time. The end time is calculated from the service duration.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = self.instance
        # Offer active services/barbers, plus the current ones when editing.
        if "service" in self.fields:
            self.fields["service"].queryset = Service.objects.filter(
                Q(is_active=True) | Q(pk=instance.service_id)
            )
        if "barber" in self.fields:
            self.fields["barber"].queryset = Barber.objects.filter(
                Q(is_active=True) | Q(pk=instance.barber_id)
            )
        if "notify_customer" in self.fields:
            self.fields["notify_customer"].initial = instance._state.adding

    def clean_customer_phone(self):
        phone = self.cleaned_data.get("customer_phone", "")
        return validate_phone_number(phone) if phone else phone

    def clean(self):
        cleaned = super().clean()
        service = cleaned.get("service")
        barber = cleaned.get("barber")
        start = cleaned.get("start_time")
        status = cleaned.get("status")
        if not (service and barber and start and status):
            return cleaned
        try:
            derived = booking.prepare_staff_change(
                self.instance, service=service, barber=barber, start=start, status=status
            )
        except DomainError as exc:
            field = {"start": "start_time"}.get(exc.field, exc.field)
            if field in self.fields:
                raise ValidationError({field: exc.message}) from exc
            raise ValidationError(exc.message) from exc
        for name, value in derived.items():
            setattr(self.instance, name, value)
        if cleaned.get("notify_customer") and not cleaned.get("customer_email"):
            self.add_error("customer_email", "Add an email address to notify the customer.")
        return cleaned


class WhenFilter(admin.SimpleListFilter):
    title = "when"
    parameter_name = "when"

    def lookups(self, request, model_admin):
        return [("today", "Today"), ("upcoming", "Upcoming"), ("past", "Past")]

    def queryset(self, request, queryset):
        now = timezone.now()
        if self.value() == "today":
            local_now = timezone.localtime(now)
            start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
            return queryset.filter(start_time__gte=start, start_time__lt=start + timedelta(days=1))
        if self.value() == "upcoming":
            return queryset.filter(start_time__gte=now)
        if self.value() == "past":
            return queryset.filter(start_time__lt=now)
        return queryset


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    form = AppointmentAdminForm
    list_display = [
        "reference",
        "local_start",
        "customer_name",
        "service",
        "barber",
        "status_badge",
        "price_at_booking",
        "email_badge",
    ]
    list_display_links = ["reference"]
    list_filter = [WhenFilter, "status", "barber", "service", "confirmation_email_status", "source"]
    search_fields = ["reference", "customer_name", "customer_email", "customer_phone"]
    date_hierarchy = "start_time"
    list_select_related = ["service", "barber"]
    list_per_page = 50
    ordering = ["-start_time"]
    actions = [
        "action_mark_completed",
        "action_mark_no_show",
        "action_cancel",
        "action_resend_confirmation",
        "action_anonymize",
    ]
    readonly_fields = [
        "reference",
        "customer",
        "end_time",
        "duration_minutes",
        "price_at_booking",
        "source",
        "policy_accepted_at",
        "cancelled_at",
        "confirmation_email_status",
        "confirmation_email_sent_at",
        "confirmation_email_error",
        "anonymized_at",
        "created_at",
        "updated_at",
    ]
    fieldsets = (
        (
            "Appointment",
            {
                "fields": (
                    "reference",
                    "status",
                    "service",
                    "barber",
                    "start_time",
                    "end_time",
                    "duration_minutes",
                    "price_at_booking",
                )
            },
        ),
        (
            "Customer",
            {"fields": ("customer_name", "customer_email", "customer_phone", "customer_notes", "customer")},
        ),
        (
            "Confirmation email",
            {
                "fields": (
                    "notify_customer",
                    "confirmation_email_status",
                    "confirmation_email_sent_at",
                    "confirmation_email_error",
                )
            },
        ),
        (
            "Record",
            {
                "classes": ("collapse",),
                "fields": ("source", "policy_accepted_at", "cancelled_at", "anonymized_at", "created_at", "updated_at"),
            },
        ),
    )

    @admin.display(description="Starts", ordering="start_time")
    def local_start(self, obj: Appointment) -> str:
        return timezone.localtime(obj.start_time).strftime("%a %d %b %Y · %H:%M")

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj: Appointment) -> str:
        return _badge(obj.status, obj.get_status_display())

    @admin.display(description="Email", ordering="confirmation_email_status")
    def email_badge(self, obj: Appointment) -> str:
        return _badge(obj.confirmation_email_status, obj.get_confirmation_email_status_display())

    # ------------------------------------------------- barbers see their own
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if own_schedule_only(request.user):
            queryset = queryset.filter(barber__user=request.user)
        return queryset

    def get_list_display(self, request):
        if own_schedule_only(request.user):
            return [name for name in self.list_display if name not in ("barber", "email_badge")]
        return self.list_display

    def get_list_filter(self, request):
        if own_schedule_only(request.user):
            return [WhenFilter, "status", "service"]
        return self.list_filter

    def get_urls(self):
        opts = self.model._meta
        return [
            path(
                "my-schedule/",
                self.admin_site.admin_view(self.my_schedule_view),
                name=f"{opts.app_label}_{opts.model_name}_my_schedule",
            ),
            *super().get_urls(),
        ]

    def my_schedule_view(self, request):
        """The signed-in barber's agenda: who is booked, day by day, for a week."""
        if not self.has_view_permission(request):
            raise PermissionDenied
        today = timezone.localdate()
        try:
            first_day = date.fromisoformat(request.GET.get("from", ""))
        except ValueError:
            first_day = today
        if abs((first_day - today).days) > 3660:  # keep date arithmetic far from year 1 / 9999
            first_day = today
        days = [first_day + timedelta(days=offset) for offset in range(SCHEDULE_DAYS)]

        barber = barber_for(request.user)
        by_day = {day: [] for day in days}
        if barber is not None:
            window_start = timezone.make_aware(datetime.combine(days[0], time.min))
            window_end = timezone.make_aware(datetime.combine(days[-1] + timedelta(days=1), time.min))
            appointments = (
                Appointment.objects.filter(
                    barber=barber, start_time__gte=window_start, start_time__lt=window_end
                )
                .exclude(status=AppointmentStatus.CANCELLED)
                .select_related("service")
                .order_by("start_time")
            )
            for appointment in appointments:
                appointment.phone_link = re.sub(r"[^\d+]", "", appointment.customer_phone)
                by_day[timezone.localdate(appointment.start_time)].append(appointment)

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "My schedule",
            "subtitle": barber.full_name if barber else None,
            "barber": barber,
            "days": [{"date": day, "is_today": day == today, "appointments": by_day[day]} for day in days],
            "total": sum(len(items) for items in by_day.values()),
            "first_day": days[0],
            "last_day": days[-1],
            "previous_from": (first_day - timedelta(days=SCHEDULE_DAYS)).isoformat(),
            "next_from": (first_day + timedelta(days=SCHEDULE_DAYS)).isoformat(),
            "showing_today": first_day == today,
        }
        return TemplateResponse(request, "admin/scheduling/appointment/my_schedule.html", context)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.anonymized_at:
            fields += ["customer_name", "customer_email", "customer_phone", "customer_notes"]
        return fields

    def has_delete_permission(self, request, obj=None):
        # Appointments are cancelled or anonymised, not deleted, to keep records consistent.
        return request.user.is_active and request.user.is_superuser

    def has_anonymize_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def save_model(self, request, obj, form, change):
        if not change:
            obj.source = BookingSource.STAFF
            obj.confirmation_email_status = EmailStatus.SKIPPED
        super().save_model(request, obj, form, change)
        if form.cleaned_data.get("notify_customer") and obj.customer_email:
            from apps.notifications.email import send_booking_confirmation

            pk, is_update = obj.pk, change
            transaction.on_commit(lambda: send_booking_confirmation(pk, is_update=is_update))
            self.message_user(request, f"A confirmation email will be sent to {obj.customer_email}.")

    # ----------------------------------------------------------------- actions
    def _apply(self, request, queryset, operation, verb: str) -> None:
        changed, problems = 0, []
        for appointment in queryset.select_related("barber", "service"):
            try:
                if operation(appointment):
                    changed += 1
            except DomainError as exc:
                problems.append(exc.message)
        if changed:
            self.message_user(request, f"{changed} appointment(s) {verb}.", messages.SUCCESS)
        for problem in problems[:10]:
            self.message_user(request, problem, messages.WARNING)
        if not changed and not problems:
            self.message_user(request, "Nothing to change.", messages.INFO)

    @admin.action(description="Mark selected as completed", permissions=["change"])
    def action_mark_completed(self, request, queryset):
        self._apply(request, queryset, booking.mark_completed, "marked as completed")

    @admin.action(description="Mark selected as no-show", permissions=["change"])
    def action_mark_no_show(self, request, queryset):
        self._apply(request, queryset, booking.mark_no_show, "marked as no-show")

    @admin.action(description="Cancel selected appointments", permissions=["change"])
    def action_cancel(self, request, queryset):
        self._apply(request, queryset, booking.cancel_appointment, "cancelled")

    @admin.action(description="Resend confirmation email", permissions=["change"])
    def action_resend_confirmation(self, request, queryset):
        from apps.notifications.email import send_booking_confirmation

        eligible = queryset.filter(status=AppointmentStatus.CONFIRMED, anonymized_at__isnull=True).exclude(
            customer_email=""
        )
        results = [send_booking_confirmation(pk) for pk in eligible.values_list("pk", flat=True)]
        sent = sum(results)
        failed = len(results) - sent
        if sent:
            self.message_user(request, f"{sent} confirmation email(s) sent.", messages.SUCCESS)
        if failed:
            self.message_user(
                request, f"{failed} email(s) could not be sent. See the email status column.", messages.ERROR
            )
        if not results:
            self.message_user(request, "Only confirmed appointments with an email address can be emailed.")

    @admin.action(description="Anonymise customer data (GDPR erasure)", permissions=["anonymize"])
    def action_anonymize(self, request, queryset):
        count = anonymize_appointments(queryset)
        self.message_user(request, f"Customer data erased from {count} appointment(s).", messages.SUCCESS)


@admin.register(WorkingHours)
class WorkingHoursAdmin(admin.ModelAdmin):
    list_display = ["barber", "day_of_week", "start_time", "end_time", "break_start", "break_end", "is_active"]
    list_filter = ["barber", "day_of_week", "is_active"]
    list_editable = ["start_time", "end_time", "break_start", "break_end", "is_active"]
    ordering = ["barber", "day_of_week"]


@admin.register(BlockedTimeSlot)
class BlockedTimeSlotAdmin(admin.ModelAdmin):
    list_display = ["who", "kind", "local_start", "local_end", "reason"]
    list_filter = ["kind", "barber"]
    search_fields = ["reason", "barber__full_name"]
    date_hierarchy = "start_time"
    ordering = ["-start_time"]

    @admin.display(description="Barber", ordering="barber__full_name")
    def who(self, obj: BlockedTimeSlot) -> str:
        return obj.barber.full_name if obj.barber else "Whole barbershop"

    @admin.display(description="Starts", ordering="start_time")
    def local_start(self, obj: BlockedTimeSlot) -> str:
        return timezone.localtime(obj.start_time).strftime("%a %d %b %Y · %H:%M")

    @admin.display(description="Ends", ordering="end_time")
    def local_end(self, obj: BlockedTimeSlot) -> str:
        return timezone.localtime(obj.end_time).strftime("%a %d %b %Y · %H:%M")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        clashes = Appointment.objects.blocking().overlapping(obj.start_time, obj.end_time)
        if obj.barber_id:
            clashes = clashes.filter(barber_id=obj.barber_id)
        count = clashes.count()
        if count:
            self.message_user(
                request,
                f"{count} confirmed appointment(s) fall within this blocked time. They have not been "
                "cancelled automatically: please review them under Appointments.",
                messages.WARNING,
            )
