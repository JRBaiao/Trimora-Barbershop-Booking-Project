from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers

from apps.core.validators import validate_person_name, validate_phone_number

from .exceptions import InvalidResetLink
from .models import CustomerProfile, email_taken, is_customer, normalise_email, split_name

User = get_user_model()

ACCOUNT_EXISTS = "An account with this email address already exists. Log in, or reset your password."
EMAIL_IN_USE = "Another account already uses this email address."
SAME_PASSWORD = "Choose a password different from your current one."


def _django_to_drf(func, value):
    try:
        return func(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc


def _check_password(password: str, user, *, field: str = "password") -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)}) from exc


def _password_field():
    return serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    # The email is also the username, which Django limits to 150 characters.
    email = serializers.EmailField(max_length=150)
    phone = serializers.CharField(max_length=32)
    password = _password_field()
    accept_privacy = serializers.BooleanField()

    def validate_name(self, value: str) -> str:
        return _django_to_drf(validate_person_name, value)

    def validate_email(self, value: str) -> str:
        email = normalise_email(value)
        if email_taken(email):
            raise serializers.ValidationError(ACCOUNT_EXISTS)
        return email

    def validate_phone(self, value: str) -> str:
        return _django_to_drf(validate_phone_number, value)

    def validate_accept_privacy(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("Please accept the privacy notice to create an account.")
        return value

    def validate(self, attrs):
        first, last = split_name(attrs["name"])
        # Same rules as staff passwords: 12+ characters, not common, not all
        # digits, not too close to the name or email address.
        candidate = User(username=attrs["email"], email=attrs["email"], first_name=first, last_name=last)
        _check_password(attrs["password"], candidate)
        return attrs

    def create(self, validated_data):
        first, last = split_name(validated_data["name"])
        email = validated_data["email"]
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=validated_data["password"],
                    first_name=first,
                    last_name=last,
                )
                CustomerProfile.objects.create(
                    user=user, phone=validated_data["phone"], privacy_accepted_at=timezone.now()
                )
        except IntegrityError as exc:  # signed up twice at the same moment
            raise serializers.ValidationError({"email": [ACCOUNT_EXISTS]}) from exc
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_email(self, value: str) -> str:
        return normalise_email(value)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value: str) -> str:
        return normalise_email(value)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    password = _password_field()

    def validate(self, attrs):
        try:
            pk = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.select_related("customer_profile").get(pk=pk)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise InvalidResetLink() from None
        # Staff passwords are managed in the admin, never from the website.
        if not is_customer(user) or not default_token_generator.check_token(user, attrs["token"]):
            raise InvalidResetLink()
        _check_password(attrs["password"], user)
        attrs["user"] = user
        return attrs


class ProfileSerializer(serializers.Serializer):
    """A logged-in customer's own details. Changing the email address (their
    log-in, and where reset links go) needs the current password."""

    name = serializers.CharField(max_length=120)
    email = serializers.EmailField(max_length=150)
    phone = serializers.CharField(max_length=32)
    current_password = serializers.CharField(
        max_length=128, trim_whitespace=False, write_only=True, required=False, allow_blank=True, default=""
    )

    def validate_name(self, value: str) -> str:
        return _django_to_drf(validate_person_name, value)

    def validate_email(self, value: str) -> str:
        email = normalise_email(value)
        if email_taken(email, exclude_user=self.context["user"]):
            raise serializers.ValidationError(EMAIL_IN_USE)
        return email

    def validate_phone(self, value: str) -> str:
        return _django_to_drf(validate_phone_number, value)

    def validate(self, attrs):
        attrs["email_changed"] = attrs["email"] != self.context["user"].email
        if attrs["email_changed"] and not attrs["current_password"]:
            raise serializers.ValidationError(
                {"current_password": ["Enter your current password to change your email address."]}
            )
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    """A new password for the logged-in customer. The view checks the current one."""

    current_password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    new_password = _password_field()

    def validate(self, attrs):
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError({"new_password": [SAME_PASSWORD]})
        _check_password(attrs["new_password"], self.context["user"], field="new_password")
        return attrs


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
