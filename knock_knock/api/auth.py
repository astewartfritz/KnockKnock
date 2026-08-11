from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
import time

from fastapi import Header, HTTPException

logger = logging.getLogger("knock_knock")

TOKEN_TTL_SECONDS = 60 * 60 * 24 * 30   # 30 days

# Subject kinds — an owner token must not be usable as a user token.
KIND_USER = "u"
KIND_OWNER = "o"

_DEV_SECRET_WARNING = (
    "KNOCK_SECRET is not set — using an ephemeral development secret. "
    "All tokens become invalid when the server restarts, and this is NOT safe "
    "for production. Set KNOCK_SECRET to a long random string."
)

_dev_secret: str | None = None


def _secret() -> bytes:
    """Signing secret from env, falling back to a per-process dev secret."""
    global _dev_secret
    env = os.environ.get("KNOCK_SECRET")
    if env:
        return env.encode()
    if _dev_secret is None:
        _dev_secret = secrets.token_hex(32)
        logger.warning(_DEV_SECRET_WARNING)
    return _dev_secret.encode()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def sign_token(subject: str, kind: str = KIND_USER, issued_at: int | None = None) -> str:
    """
    Create a signed, expiring bearer token.

    Format: <kind>.<subject>.<issued_at>.<hmac>
    Stateless by design — no session table, and the payload is readable but
    not forgeable without the secret.
    """
    issued = issued_at if issued_at is not None else int(time.time())
    payload = f"{kind}.{subject}.{issued}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{_b64(sig)}"


def verify_token_details(
    token: str, expected_kind: str = KIND_USER
) -> tuple[str, int] | None:
    """
    Return (subject, issued_at) if the token is valid, unexpired, and of the
    expected kind.

    The issue time is exposed so a caller can reject tokens minted before some
    later event — releasing or reassigning a business name, for instance.
    """
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 4:
        return None

    kind, subject, issued_str, sig = parts
    if kind != expected_kind:
        return None

    payload = f"{kind}.{subject}.{issued_str}"
    expected_sig = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected_sig):
        return None

    try:
        issued = int(issued_str)
    except ValueError:
        return None
    if time.time() - issued > TOKEN_TTL_SECONDS:
        return None

    return (subject, issued)


def verify_token(token: str, expected_kind: str = KIND_USER) -> str | None:
    """Return the subject if the token is valid, unexpired, and of the expected kind."""
    details = verify_token_details(token, expected_kind)
    return details[0] if details else None


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return authorization.split(" ", 1)[1].strip()


async def require_user(authorization: str | None = Header(default=None)) -> str:
    """FastAPI dependency: resolve the authenticated user_id or reject."""
    subject = verify_token(_bearer(authorization), KIND_USER)
    if not subject:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return subject


async def require_owner_token(
    authorization: str | None = Header(default=None)
) -> tuple[str, int]:
    """Resolve (owner_id, issued_at) from an owner token, or reject."""
    details = verify_token_details(_bearer(authorization), KIND_OWNER)
    if not details:
        raise HTTPException(status_code=401, detail="Invalid or expired owner token")
    return details


async def require_owner(authorization: str | None = Header(default=None)) -> str:
    """
    FastAPI dependency: resolve the authenticated owner_id or reject.

    Signature only. Routes that mutate an owner's events use the registry-aware
    dependency in the events router, which additionally checks that the name is
    still held by the account the token was issued to.
    """
    subject = verify_token(_bearer(authorization), KIND_OWNER)
    if not subject:
        raise HTTPException(status_code=401, detail="Invalid or expired owner token")
    return subject


async def require_admin(x_admin_secret: str | None = Header(default=None)) -> None:
    """
    Gate for /api/admin/*.

    When KNOCK_ADMIN_SECRET is set the header must match it. When it is unset
    the routes stay open so the documented quick-start (seed demo data) works
    out of the box — the server logs a warning at startup in that case.
    """
    configured = os.environ.get("KNOCK_ADMIN_SECRET")
    if not configured:
        return
    if not x_admin_secret or not hmac.compare_digest(x_admin_secret, configured):
        raise HTTPException(status_code=403, detail="Admin credentials required")


def admin_is_open() -> bool:
    return not os.environ.get("KNOCK_ADMIN_SECRET")
