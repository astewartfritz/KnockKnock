"""
Outbound email, over stdlib SMTP.

Uses smtplib rather than a provider SDK so sending stays dependency-free and
works against any SMTP host. When SMTP is not configured the message is logged
instead of sent, which keeps local development usable — the sign-in link is
readable in the server output — without ever putting that link in an HTTP
response, where anyone who could ask for a link could also read it.
"""

from __future__ import annotations

import logging
import os
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage

logger = logging.getLogger("knock_knock")


@dataclass
class SendResult:
    ok: bool
    delivered: bool = False     # False when only logged
    error: str = ""


def smtp_configured() -> bool:
    return bool(os.environ.get("KNOCK_SMTP_HOST"))


def unavailable_reason() -> str:
    if smtp_configured():
        return ""
    return (
        "KNOCK_SMTP_HOST is not set — sign-in links are written to the server log "
        "instead of emailed."
    )


def from_address() -> str:
    return os.environ.get("KNOCK_MAIL_FROM", "Knock Knock <no-reply@knock.test>")


def app_base_url() -> str:
    """Where the links in outbound mail should point."""
    return os.environ.get("KNOCK_APP_URL", "http://localhost:3000").rstrip("/")


def send_email(to: str, subject: str, body: str) -> SendResult:
    if not smtp_configured():
        # Deliberately server-side only.
        logger.warning(
            "Email not sent (SMTP unconfigured). To: %s | Subject: %s\n%s",
            to, subject, body,
        )
        return SendResult(ok=True, delivered=False, error=unavailable_reason())

    message = EmailMessage()
    message["From"] = from_address()
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    host = os.environ["KNOCK_SMTP_HOST"]
    port = int(os.environ.get("KNOCK_SMTP_PORT", "587"))
    username = os.environ.get("KNOCK_SMTP_USER", "")
    password = os.environ.get("KNOCK_SMTP_PASSWORD", "")
    use_tls = os.environ.get("KNOCK_SMTP_TLS", "true").lower() != "false"

    try:
        with smtplib.SMTP(host, port, timeout=20) as smtp:
            if use_tls:
                smtp.starttls(context=ssl.create_default_context())
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
        return SendResult(ok=True, delivered=True)
    except Exception as exc:
        # Surfaced to the caller, which still answers the request generically —
        # a delivery failure must not become an account-existence oracle.
        logger.error(f"Email send failed for {to}: {exc}")
        return SendResult(ok=False, error=str(exc))


def sign_in_email(token: str) -> tuple[str, str]:
    """Subject and body for a magic-link sign-in message."""
    link = f"{app_base_url()}/auth/verify?token={token}"
    body = (
        "Someone asked to sign in to Knock Knock with this email address.\n\n"
        f"Open this link to sign in:\n{link}\n\n"
        "The link works once and expires in 15 minutes.\n"
        "If this wasn't you, you can ignore this email — nothing has changed.\n"
    )
    return ("Your Knock Knock sign-in link", body)
