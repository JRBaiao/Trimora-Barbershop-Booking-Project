"""Consistent error envelope for the public API.

Every error response has the shape::

    {"error": {"code": "slot_unavailable", "message": "…", "fields": {…}}}
"""

from __future__ import annotations

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger("trimora.api")


class DomainError(Exception):
    """Base class for business-rule violations raised by service functions."""

    code = "error"
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = "The request could not be completed."

    def __init__(self, message: str | None = None, *, code: str | None = None, field: str | None = None):
        self.message = message or self.default_message
        if code:
            self.code = code
        self.field = field
        super().__init__(self.message)


class CsrfFailed(exceptions.PermissionDenied):
    """A signed-in request arrived without a valid CSRF token, e.g. after the
    customer logged in again in another tab. Clients fetch a fresh token and retry."""

    default_detail = "Your session has changed. Please try again."
    default_code = "csrf_failed"


_DRF_CODES: dict[type, tuple[str, str | None]] = {
    CsrfFailed: ("csrf_failed", None),
    exceptions.ValidationError: ("validation_error", "Please correct the highlighted fields."),
    exceptions.ParseError: ("invalid_request", "The request body could not be parsed."),
    exceptions.UnsupportedMediaType: ("unsupported_media_type", "Requests must be sent as JSON."),
    exceptions.NotAuthenticated: ("not_authenticated", "Authentication is required."),
    exceptions.AuthenticationFailed: ("not_authenticated", "Authentication failed."),
    exceptions.PermissionDenied: ("permission_denied", "You do not have permission to perform this action."),
    exceptions.NotFound: ("not_found", "The requested resource was not found."),
    exceptions.MethodNotAllowed: ("method_not_allowed", None),
    exceptions.Throttled: ("rate_limited", None),
}


def _error_response(code: str, message: str, status_code: int, fields=None, headers=None) -> Response:
    body = {"error": {"code": code, "message": message, "fields": fields or {}}}
    return Response(body, status=status_code, headers=headers)


def _first_message(detail) -> str | None:
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    if isinstance(detail, dict) and detail:
        return _first_message(next(iter(detail.values())))
    if detail:
        return str(detail)
    return None


def api_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        fields = {exc.field: [exc.message]} if exc.field else {}
        return _error_response(exc.code, exc.message, exc.status_code, fields)

    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(detail=getattr(exc, "message_dict", None) or exc.messages)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return _error_response(
            "server_error",
            "Something went wrong on our side. Please try again or contact the barbershop.",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code, message = "error", None
    for exc_type, (mapped_code, mapped_message) in _DRF_CODES.items():
        if isinstance(exc, exc_type):
            code, message = mapped_code, mapped_message
            break

    fields = {}
    if isinstance(exc, exceptions.ValidationError):
        detail = response.data
        if isinstance(detail, dict):
            non_field = detail.pop("non_field_errors", None)
            fields = detail
            if non_field:
                message = _first_message(non_field)
        elif isinstance(detail, list):
            message = _first_message(detail) or message
    elif isinstance(exc, exceptions.Throttled):
        wait = int(exc.wait or 60)
        message = f"Too many requests. Please try again in {wait} seconds."
    if message is None:
        message = _first_message(response.data) or "The request could not be completed."

    headers = {k: v for k, v in response.items() if k in ("Retry-After", "Allow", "WWW-Authenticate")}
    return _error_response(code, message, response.status_code, fields, headers)
