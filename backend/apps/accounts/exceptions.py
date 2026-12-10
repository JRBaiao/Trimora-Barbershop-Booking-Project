from rest_framework import status

from apps.core.exceptions import DomainError


class InvalidCredentials(DomainError):
    code = "invalid_credentials"
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "The email address or password is incorrect."


class LoginLocked(DomainError):
    code = "login_locked"
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_message = "Too many failed attempts. Please wait a few minutes and try again."


class InvalidResetLink(DomainError):
    code = "invalid_reset_link"
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "This password reset link is invalid or has expired. Please request a new one."
