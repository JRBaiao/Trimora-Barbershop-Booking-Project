"""Optional customer accounts.

A customer account is an ordinary Django user that is never staff, plus a
CustomerProfile. The username is the email address in lower case, so accounts
read clearly in the admin and two customers can never share an address. The
name lives on the user (first and last name), the phone number on the profile.

Booking never requires an account: it only saves typing and lets customers see
the appointments they booked while logged in.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Q


class CustomerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer_profile"
    )
    phone = models.CharField(max_length=32)
    privacy_accepted_at = models.DateTimeField(
        "privacy notice accepted", help_text="When the customer accepted the privacy notice on sign-up."
    )
    created_at = models.DateTimeField("signed up", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "customer account"
        verbose_name_plural = "customer accounts"

    def __str__(self) -> str:
        return self.user.email

    @property
    def full_name(self) -> str:
        return self.user.get_full_name()


def is_customer(user) -> bool:
    """True for a signed-in, active customer account, never for staff.

    Staff who are signed in to the admin in the same browser are treated as
    anonymous visitors on the website.
    """
    if user is None or not user.is_authenticated or not user.is_active:
        return False
    if user.is_staff or user.is_superuser:
        return False
    try:
        user.customer_profile
    except CustomerProfile.DoesNotExist:
        return False
    return True


def normalise_email(value: str) -> str:
    return value.strip().lower()


def split_name(full_name: str) -> tuple[str, str]:
    """'Jean-Claude Van Damme' -> ('Jean-Claude', 'Van Damme'). Joining them gives the name back."""
    first, _, last = " ".join(full_name.split()).partition(" ")
    return first, last


def customer_data(user) -> dict:
    return {"name": user.get_full_name(), "email": user.email, "phone": user.customer_profile.phone}


def email_taken(email: str, *, exclude_user=None) -> bool:
    """Whether another account already logs in with this (normalised) address."""
    accounts = get_user_model().objects.filter(
        Q(username__iexact=email) | Q(email__iexact=email, customer_profile__isnull=False)
    )
    if exclude_user is not None:
        accounts = accounts.exclude(pk=exclude_user.pk)
    return accounts.exists()


def update_customer(user, *, name: str, email: str, phone: str) -> None:
    """Change a customer's saved details. The email is also their username (log-in).

    Appointments already booked keep the details given when booking.
    """
    user.first_name, user.last_name = split_name(name)
    user.email = user.username = email
    user.save(update_fields=["first_name", "last_name", "email", "username"])
    profile = user.customer_profile
    profile.phone = phone
    profile.save(update_fields=["phone", "updated_at"])
