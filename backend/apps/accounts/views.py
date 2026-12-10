"""Customer account API: sign up, log in and out, password reset, own bookings,
editing one's details, changing the password and deleting the account.

Authentication uses Django's session cookie (HttpOnly, SameSite=Lax, Secure in
production). The CSRF cookie is HttpOnly too, so the token is handed to the
website in response bodies and sent back in the X-CSRFToken header.
"""

from __future__ import annotations

import hashlib
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import BusinessSettings
from apps.core.throttling import AccountRateThrottle
from apps.core.utils import get_client_ip
from apps.scheduling.models import Appointment, AppointmentStatus
from apps.scheduling.serializers import AppointmentConfirmationSerializer

from .authentication import CustomerSessionAuthentication, enforce_csrf
from .emails import send_password_reset
from .exceptions import InvalidCredentials, LoginLocked
from .models import customer_data, is_customer, update_customer
from .serializers import (
    EMAIL_IN_USE,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileSerializer,
    RegisterSerializer,
)

User = get_user_model()
logger = logging.getLogger("trimora.accounts")

# Path of the website page that sets a new password (a React route).
RESET_PAGE_PATH = "/account/reset-password"
# One reset email per address per this many seconds, against email flooding.
RESET_EMAIL_INTERVAL_SECONDS = 120
PAST_APPOINTMENTS_LIMIT = 50


def _hashed(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def session_payload(request, *, with_csrf: bool) -> dict:
    user = request.user
    return {
        "customer": customer_data(user) if is_customer(user) else None,
        "csrf_token": get_token(request) if with_csrf else None,
    }


def sign_in(request, user) -> None:
    login(request, user)
    # Customers stay logged in longer than staff (whose sessions last a working day).
    request.session.set_expiry(settings.CUSTOMER_SESSION_AGE)


class LoginLockout:
    """Locks customer log-in for an IP address after repeated failures.

    Separate from the admin's lockout, so one never blocks the other.
    """

    def __init__(self, request):
        self.key = f"customer-login-failures:{_hashed(get_client_ip(request))}"

    def is_locked(self) -> bool:
        return cache.get(self.key, 0) >= settings.CUSTOMER_LOGIN_MAX_ATTEMPTS

    def ensure_not_locked(self) -> None:
        if self.is_locked():
            minutes = max(1, settings.CUSTOMER_LOGIN_LOCKOUT_SECONDS // 60)
            raise LoginLocked(f"Too many failed attempts. Please try again in {minutes} minutes.")

    def record_failure(self) -> None:
        cache.set(self.key, cache.get(self.key, 0) + 1, timeout=settings.CUSTOMER_LOGIN_LOCKOUT_SECONDS)

    def clear(self) -> None:
        cache.delete(self.key)


def confirm_password(request, user, password: str, *, field: str) -> None:
    """Re-check the password before a sensitive change. Wrong guesses count
    towards the log-in lockout, so a borrowed session can't be used to guess it."""
    lockout = LoginLockout(request._request)
    lockout.ensure_not_locked()
    if not user.check_password(password):
        lockout.record_failure()
        raise serializers.ValidationError({field: ["Your password is incorrect."]})


class IsCustomer(BasePermission):
    def has_permission(self, request, view) -> bool:
        return is_customer(request.user)


class AccountAPIMixin:
    authentication_classes = [CustomerSessionAuthentication]
    permission_classes = [AllowAny]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        # Personal data: never stored by browsers or shared caches.
        add_never_cache_headers(response)
        return response


class CsrfProtectedMixin:
    """Check the CSRF token on every form post, signed in or not, so another
    site cannot log a visitor in to an account of its choosing (login CSRF)."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        enforce_csrf(request)


class SessionView(AccountAPIMixin, APIView):
    """Who is logged in. A CSRF token is only issued to signed-in customers,
    so visitors who never log in get no cookies at all."""

    def get(self, request):
        return Response(session_payload(request, with_csrf=is_customer(request.user)))


class CsrfTokenView(AccountAPIMixin, APIView):
    """A CSRF token for the log-in, sign-up and password forms."""

    def get(self, request):
        return Response({"csrf_token": get_token(request)})


class RegisterView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    throttle_classes = [AccountRateThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        sign_in(request, user)
        return Response(session_payload(request, with_csrf=True), status=status.HTTP_201_CREATED)


class LoginView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    throttle_classes = [AccountRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lockout = LoginLockout(request._request)
        lockout.ensure_not_locked()

        user = authenticate(
            request._request,
            username=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        # Staff accounts can't sign in here: they use the admin's own login.
        if user is None or not is_customer(user):
            lockout.record_failure()
            raise InvalidCredentials()

        lockout.clear()
        sign_in(request, user)
        return Response(session_payload(request, with_csrf=True))


class LogoutView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    def post(self, request):
        # Only a customer session is ended; an admin session is left alone.
        if is_customer(request.user):
            logout(request)
        return Response(session_payload(request, with_csrf=True))


class ProfileView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    """Change the logged-in customer's name, email address or phone number."""

    permission_classes = [IsCustomer]
    throttle_classes = [AccountRateThrottle]

    def put(self, request):
        user = request.user
        serializer = ProfileSerializer(data=request.data, context={"user": user})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["email_changed"]:
            # The email is the log-in, and where password reset links are sent.
            confirm_password(request, user, data["current_password"], field="current_password")
        try:
            with transaction.atomic():
                update_customer(user, name=data["name"], email=data["email"], phone=data["phone"])
        except IntegrityError as exc:  # the address was taken at the same moment
            raise serializers.ValidationError({"email": [EMAIL_IN_USE]}) from exc
        return Response(session_payload(request, with_csrf=True))


class ChangePasswordView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    """Change the logged-in customer's password, after checking the current one.

    This browser stays logged in; every other session of the account is signed
    out, and password reset links sent earlier stop working.
    """

    permission_classes = [IsCustomer]
    throttle_classes = [AccountRateThrottle]

    def post(self, request):
        user = request.user
        serializer = ChangePasswordSerializer(data=request.data, context={"user": user})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        confirm_password(request, user, data["current_password"], field="current_password")
        user.set_password(data["new_password"])
        user.save(update_fields=["password"])
        update_session_auth_hash(request._request, user)
        logger.info("Customer account %s changed its password", user.pk)
        return Response(session_payload(request, with_csrf=True))


class DeleteAccountView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    """Delete the logged-in customer's account, after checking their password.

    The login and saved details go. Appointments stay in the schedule with the
    details given when booking (upcoming ones are not cancelled), unlinked, and
    are anonymised after the retention period like every other booking.
    """

    permission_classes = [IsCustomer]
    throttle_classes = [AccountRateThrottle]

    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        confirm_password(request, user, serializer.validated_data["password"], field="password")
        account_id = user.pk
        user.delete()
        logout(request)
        logger.info("Customer account %s deleted by its owner", account_id)
        return Response(session_payload(request, with_csrf=True))


class MyAppointmentsView(AccountAPIMixin, APIView):
    """The signed-in customer's own appointments, booked while logged in."""

    permission_classes = [IsCustomer]

    def get(self, request):
        now = timezone.now()
        mine = Appointment.objects.filter(customer=request.user).select_related("service", "barber")
        is_upcoming = {"status": AppointmentStatus.CONFIRMED, "end_time__gt": now}
        upcoming = mine.filter(**is_upcoming).order_by("start_time")
        past = mine.exclude(**is_upcoming).order_by("-start_time")[:PAST_APPOINTMENTS_LIMIT]

        context = {"tz": BusinessSettings.load().tzinfo}
        return Response(
            {
                "upcoming": AppointmentConfirmationSerializer(upcoming, many=True, context=context).data,
                "past": AppointmentConfirmationSerializer(past, many=True, context=context).data,
            }
        )


class PasswordResetRequestView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    throttle_classes = [AccountRateThrottle]
    MESSAGE = (
        "If there is an account for this email address, we've sent it a link to choose a new password."
    )

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.select_related("customer_profile").filter(username=email).first()
        # The answer is the same whether or not the account exists, so this
        # form can't be used to find out who has an account.
        if user is not None and is_customer(user):
            if cache.add(f"password-reset-sent:{_hashed(email)}", True, timeout=RESET_EMAIL_INTERVAL_SECONDS):
                send_password_reset(user, reset_url=self._reset_url(request, user))
        return Response({"detail": self.MESSAGE})

    @staticmethod
    def _reset_url(request, user) -> str:
        params = urlencode(
            {"uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": default_token_generator.make_token(user)}
        )
        # In the fragment, not the query string: browsers never send it to the
        # server, so the token stays out of access logs and Referer headers.
        return f"{request.build_absolute_uri(RESET_PAGE_PATH)}#{params}"


class PasswordResetConfirmView(CsrfProtectedMixin, AccountAPIMixin, APIView):
    throttle_classes = [AccountRateThrottle]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.set_password(serializer.validated_data["password"])
        # Changing the password also signs out every other session of this account.
        user.save(update_fields=["password"])
        sign_in(request, user)
        return Response(session_payload(request, with_csrf=True))
