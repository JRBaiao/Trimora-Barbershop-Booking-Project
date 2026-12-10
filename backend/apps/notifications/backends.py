"""Django email backend that delivers through the Resend HTTP API.

Using Django's email abstraction means the application code only ever calls
`EmailMultiAlternatives.send()`. Locally the console backend is used instead,
so no API key is needed for development.
"""

from __future__ import annotations

import logging

import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger("trimora.email")


class ResendError(Exception):
    pass


class ResendEmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently: bool = False, api_key: str | None = None, timeout: int | None = None, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.api_key = api_key or settings.RESEND_API_KEY
        self.api_url = settings.RESEND_API_URL
        self.timeout = timeout or settings.RESEND_TIMEOUT_SECONDS
        self.session: requests.Session | None = None

    def open(self) -> bool:
        if self.session is not None:
            return False
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "trimora-booking/1.0",
            }
        )
        return True

    def close(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session = None

    def send_messages(self, email_messages) -> int:
        if not email_messages:
            return 0
        if not self.api_key:
            if self.fail_silently:
                return 0
            raise ImproperlyConfigured("RESEND_API_KEY is not set.")

        created_session = self.open()
        sent = 0
        try:
            for message in email_messages:
                try:
                    self._send(message)
                    sent += 1
                except Exception:
                    if not self.fail_silently:
                        raise
        finally:
            if created_session:
                self.close()
        return sent

    @staticmethod
    def build_payload(message) -> dict:
        payload = {
            "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
            "to": list(message.to),
            "subject": message.subject,
            "text": message.body,
        }
        if message.cc:
            payload["cc"] = list(message.cc)
        if message.bcc:
            payload["bcc"] = list(message.bcc)
        if message.reply_to:
            payload["reply_to"] = list(message.reply_to)
        for content, mimetype in getattr(message, "alternatives", []) or []:
            if mimetype == "text/html":
                payload["html"] = content
        return payload

    def _send(self, message) -> None:
        headers = {}
        idempotency_key = (message.extra_headers or {}).get("X-Entity-Ref-ID")
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        response = self.session.post(
            self.api_url, json=self.build_payload(message), headers=headers, timeout=self.timeout
        )
        if response.status_code >= 400:
            # The response body never contains the API key; truncate defensively.
            raise ResendError(f"Resend API returned HTTP {response.status_code}: {response.text[:300]}")
        logger.info("Email accepted by Resend (id=%s)", response.json().get("id", "?"))
