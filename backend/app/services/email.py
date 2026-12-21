import base64
import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger("email")


@dataclass
class EmailMessage:
    to: str
    subject: str
    body: str
    html: str | None = None
    # Pictures sent inside the message and referenced from the HTML as src="cid:<name>" (PNG bytes).
    # They show even where mail clients block remote images, e.g. in the spam folder.
    inline_images: dict[str, bytes] | None = None


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class LogEmailSender:
    """Development/testing sender: keeps messages in memory and logs them."""

    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
        logger.info("EMAIL to=%s subject=%s", message.to, message.subject)


class ResendEmailSender:
    def __init__(self, api_key: str, sender: str) -> None:
        self._api_key = api_key
        self._sender = sender

    def send(self, message: EmailMessage) -> None:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={
                "from": self._sender,
                "to": [message.to],
                "subject": message.subject,
                "text": message.body,
                **({"html": message.html} if message.html else {}),
                **(
                    {
                        "attachments": [
                            {
                                "filename": f"{name}.png",
                                "content": base64.b64encode(data).decode(),
                                "content_id": name,
                            }
                            for name, data in message.inline_images.items()
                        ]
                    }
                    if message.inline_images
                    else {}
                ),
            },
            timeout=10,
        )
        response.raise_for_status()


class SmtpEmailSender:
    """Sends through an SMTP server with STARTTLS (e.g. Gmail with an app password)."""

    def __init__(self, host: str, port: int, user: str, password: str, sender: str) -> None:
        self._host, self._port = host, port
        self._user, self._password, self._sender = user, password, sender

    def send(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        if message.html:
            mime.add_alternative(message.html, subtype="html")
            for name, data in (message.inline_images or {}).items():
                mime.get_payload()[1].add_related(data, "image", "png", cid=f"<{name}>")
        with smtplib.SMTP(self._host, self._port, timeout=15) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(self._user, self._password)
            server.send_message(mime)


_sender: EmailSender | None = None


def get_email_sender() -> EmailSender:
    global _sender
    if _sender is None:
        settings = get_settings()
        if settings.email_backend == "resend":
            _sender = ResendEmailSender(settings.resend_api_key, settings.email_from)
        elif settings.email_backend == "smtp":
            _sender = SmtpEmailSender(
                settings.smtp_host,
                settings.smtp_port,
                settings.smtp_user,
                settings.smtp_password,
                settings.email_from or settings.smtp_user,
            )
        else:
            _sender = LogEmailSender()
    return _sender


def set_email_sender(sender: EmailSender | None) -> None:
    """Override the sender (tests)."""
    global _sender
    _sender = sender
