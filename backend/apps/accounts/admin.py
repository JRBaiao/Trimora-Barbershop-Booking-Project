from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.utils import timezone

from apps.core.validators import validate_person_name, validate_phone_number

from .models import CustomerProfile, email_taken, normalise_email, split_name


class CustomerProfileForm(forms.ModelForm):
    """Edit a customer's saved details. The email is also their log-in."""

    name = forms.CharField(max_length=120)
    email = forms.EmailField(max_length=150, help_text="Also what the customer logs in with.")

    class Meta:
        model = CustomerProfile
        fields = ["phone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["name"].initial = self.instance.full_name
            self.fields["email"].initial = self.instance.user.email

    def clean_name(self):
        return validate_person_name(self.cleaned_data["name"])

    def clean_phone(self):
        return validate_phone_number(self.cleaned_data["phone"])

    def clean_email(self):
        email = normalise_email(self.cleaned_data["email"])
        if email_taken(email, exclude_user=self.instance.user):
            raise forms.ValidationError("Another account already uses this email address.")
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name, user.last_name = split_name(self.cleaned_data["name"])
        user.email = user.username = self.cleaned_data["email"]
        if commit:
            user.save()
            profile.save()
        return profile


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    """Customers sign up on the website; staff can look accounts up, correct
    their details and delete them.

    Deleting an account removes the login and the saved details. Appointments
    booked with it stay in the schedule (they keep the details given when
    booking) and are no longer linked to an account.
    """

    form = CustomerProfileForm
    list_display = ["email", "name", "phone", "bookings", "created_at", "last_login"]
    list_select_related = ["user"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "phone"]
    ordering = ["-created_at"]
    fields = ["name", "email", "phone", "bookings", "privacy_accepted_at", "created_at", "last_login"]
    readonly_fields = ["bookings", "privacy_accepted_at", "created_at", "last_login"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(bookings_count=Count("user__customer_appointments"))

    @admin.display(description="Email", ordering="user__email")
    def email(self, obj: CustomerProfile) -> str:
        return obj.user.email

    @admin.display(description="Name", ordering="user__first_name")
    def name(self, obj: CustomerProfile) -> str:
        return obj.full_name

    @admin.display(description="Bookings", ordering="bookings_count")
    def bookings(self, obj: CustomerProfile) -> int:
        return getattr(obj, "bookings_count", 0)

    @admin.display(description="Last login", ordering="user__last_login")
    def last_login(self, obj: CustomerProfile) -> str:
        if not obj.user.last_login:
            return "—"
        return timezone.localtime(obj.user.last_login).strftime("%d %b %Y · %H:%M")

    def has_add_permission(self, request):
        return False  # customers sign up on the website

    def save_model(self, request, obj, form, change):
        obj.user.save()
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        obj.user.delete()

    def delete_queryset(self, request, queryset):
        get_user_model().objects.filter(customer_profile__in=queryset).delete()
