"""
Web Push (RFC 8291 payload encryption, RFC 8292 VAPID auth).

Encrypting a push payload needs P-256 ECDH, HKDF and AES-GCM, none of which
are in the standard library, so this is the one place the project takes an
optional third-party dependency. Everything degrades gracefully: without
`pywebpush` installed or VAPID keys configured, push is reported as
unavailable and the polling path continues to work unchanged.

Setup:
    pip install -e ".[push]"
    python -m knock_knock.delivery.webpush     # prints the env vars to set
"""

from __future__ import annotations

import base64
import json
import logging
import os
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("knock_knock")

# Push services reject anything larger; we keep payloads far below this.
MAX_PAYLOAD_BYTES = 3800

# Endpoint is permanently gone — the subscription should be deleted.
GONE_STATUSES = {404, 410}


@dataclass
class PushResult:
    ok: bool
    status: int = 0
    error: str = ""
    gone: bool = False      # subscription is dead and should be pruned


def _pywebpush():
    try:
        from pywebpush import WebPushException, webpush
        return webpush, WebPushException
    except ImportError:
        return None, None


def library_available() -> bool:
    return _pywebpush()[0] is not None


def public_key() -> str:
    """Base64url VAPID public key the browser needs as applicationServerKey."""
    return os.environ.get("KNOCK_VAPID_PUBLIC_KEY", "")


def _private_key() -> str:
    return os.environ.get("KNOCK_VAPID_PRIVATE_KEY", "")


def _subject() -> str:
    # RFC 8292 requires a contact the push service can reach on abuse.
    return os.environ.get("KNOCK_VAPID_SUBJECT", "mailto:admin@knock.test")


def keys_configured() -> bool:
    return bool(public_key() and _private_key())


def push_available() -> bool:
    return library_available() and keys_configured()


def unavailable_reason() -> str:
    if not library_available():
        return "pywebpush is not installed — run: pip install -e '.[push]'"
    if not keys_configured():
        return (
            "KNOCK_VAPID_PUBLIC_KEY / KNOCK_VAPID_PRIVATE_KEY are not set — run: "
            "python -m knock_knock.delivery.webpush"
        )
    return ""


def generate_keys() -> tuple[str, str]:
    """
    Generate a VAPID keypair.

    Returns (private_key_b64url_der, public_key_b64url_raw). The private key is
    single-line base64url DER so it drops straight into an env var, and the
    public key is the 65-byte uncompressed P-256 point the browser expects.
    """
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    der = key.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    raw_public = key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return (_b64(der), _b64(raw_public))


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def send_push(subscription: dict, payload: dict, ttl: int = 3600) -> PushResult:
    """
    Encrypt and deliver a payload to one subscription.

    `subscription` is the browser's PushSubscription JSON:
        {"endpoint": ..., "keys": {"p256dh": ..., "auth": ...}}
    """
    if not push_available():
        return PushResult(ok=False, error=unavailable_reason())

    webpush, WebPushException = _pywebpush()
    body = json.dumps(payload)
    if len(body.encode()) > MAX_PAYLOAD_BYTES:
        return PushResult(ok=False, error="Payload too large")

    try:
        response = webpush(
            subscription_info=subscription,
            data=body,
            vapid_private_key=_private_key(),
            vapid_claims={"sub": _subject()},
            ttl=ttl,
        )
        return PushResult(ok=True, status=getattr(response, "status_code", 201))
    except WebPushException as exc:  # type: ignore[misc]
        status = getattr(exc.response, "status_code", 0) if exc.response is not None else 0
        return PushResult(
            ok=False,
            status=status,
            error=str(exc),
            gone=status in GONE_STATUSES,
        )
    except Exception as exc:  # network failure, bad key, ...
        return PushResult(ok=False, error=str(exc))


def knock_payload(
    knock_id: str,
    event_id: str,
    event_name: str,
    explain: str,
    category: str = "",
    distance_miles: float = 0.0,
) -> dict:
    """The message shape the service worker renders."""
    return {
        "type": "knock",
        "knock_id": knock_id,
        "event_id": event_id,
        "title": f"Knock knock — {event_name}",
        "body": explain,
        "category": category,
        "distance_miles": distance_miles,
        "url": f"/event/{event_id}",
    }


if __name__ == "__main__":
    private, public = generate_keys()
    print("# Add these to your environment (keep the private key secret):")
    print(f"export KNOCK_VAPID_PUBLIC_KEY={public}")
    print(f"export KNOCK_VAPID_PRIVATE_KEY={private}")
    print('export KNOCK_VAPID_SUBJECT="mailto:you@example.com"')
