from django.core.mail.backends.base import BaseEmailBackend


class ExplodingEmailBackend(BaseEmailBackend):
    """Simulates an email provider outage."""

    def send_messages(self, email_messages):
        raise ConnectionError("Email provider unreachable")
