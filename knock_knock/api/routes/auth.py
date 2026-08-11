from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from knock_knock.api.auth import KIND_USER, require_user, sign_token
from knock_knock.core.store import LoginTokenStore, UserStore
from knock_knock.delivery import mailer

logger = logging.getLogger("knock_knock")

router = APIRouter(prefix="/api/auth", tags=["auth"])

_user_store: UserStore | None = None
_login_store: LoginTokenStore | None = None

# One link per address per minute stops the endpoint being used to flood
# somebody's inbox. The per-client ceiling is a short burst rather than a hard
# interval: users mistype their address, and behind NAT an office or mobile
# carrier shares a single IP, so a one-at-a-time rule would lock out
# bystanders.
EMAIL_INTERVAL_SECONDS = 60
CLIENT_MAX_PER_MINUTE = 5
CLIENT_WINDOW_SECONDS = 60
_last_request_by_email: dict[str, float] = {}
_client_hits: dict[str, list[float]] = {}

# Every request-link response is this, regardless of whether the account
# exists — otherwise the endpoint reports who has an account here.
GENERIC_REPLY = {
    "sent": True,
    "message": "If that address has an account, a sign-in link is on its way.",
}


def init(user_store: UserStore, login_store: LoginTokenStore):
    global _user_store, _login_store
    _user_store = user_store
    _login_store = login_store


class RequestLinkRequest(BaseModel):
    email: str


class VerifyRequest(BaseModel):
    token: str


def _email_throttled(email: str) -> bool:
    now = time.time()
    if now - _last_request_by_email.get(email, 0.0) < EMAIL_INTERVAL_SECONDS:
        return True
    _last_request_by_email[email] = now
    return False


def _client_throttled(client: str) -> bool:
    now = time.time()
    hits = [t for t in _client_hits.get(client, []) if now - t < CLIENT_WINDOW_SECONDS]
    if len(hits) >= CLIENT_MAX_PER_MINUTE:
        _client_hits[client] = hits
        return True
    hits.append(now)
    _client_hits[client] = hits
    return False


def reset_rate_limits():
    """Clear throttle state. Used by tests that exercise several sign-ins."""
    _last_request_by_email.clear()
    _client_hits.clear()


@router.post("/request-link")
async def request_link(body: RequestLinkRequest, request: Request):
    """
    Email a single-use sign-in link.

    Answers identically whether or not the address is registered, so it cannot
    be used to discover who has an account.
    """
    email = body.email.strip().lower()
    client = request.client.host if request.client else "unknown"

    if _client_throttled(client):
        raise HTTPException(status_code=429, detail="Too many requests — try again shortly.")

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Enter a valid email address")

    # Rate limited per address before the lookup, so timing does not leak
    # whether the account exists either.
    if _email_throttled(email):
        return GENERIC_REPLY

    user = _user_store.get_by_email(email)
    if not user:
        logger.info(f"Sign-in link requested for unregistered address: {email}")
        return GENERIC_REPLY

    token = _login_store.issue(user.id)
    subject, text = mailer.sign_in_email(token)
    mailer.send_email(user.email, subject, text)
    return GENERIC_REPLY


@router.post("/verify")
async def verify(body: VerifyRequest):
    """
    Redeem a sign-in link and return a session token.

    A POST rather than a GET on purpose: mail scanners and browser prefetchers
    follow links, and a token consumed by a GET would already be spent by the
    time the recipient clicked it.
    """
    user_id = _login_store.consume(body.token)
    if not user_id:
        raise HTTPException(
            status_code=400,
            detail="That sign-in link has expired or already been used. Request a new one.",
        )

    user = _user_store.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Account no longer exists")

    # Opening a link sent to the address is the proof that the address is real.
    if not user.email_verified:
        user.email_verified = True
        user.updated_at = datetime.now(timezone.utc).isoformat()
        _user_store.save(user)

    return {
        "user_id": user.id,
        "token": sign_token(user.id, KIND_USER),
        "email": user.email,
        "email_verified": user.email_verified,
    }


@router.get("/me")
async def me(user_id: str = Depends(require_user)):
    """Who the current session token belongs to."""
    user = _user_store.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Account no longer exists")
    return {
        "user_id": user.id,
        "email": user.email,
        "email_verified": user.email_verified,
        "signup_tier": user.signup_tier.value,
    }


@router.get("/status")
async def status():
    """Whether sign-in emails will actually be delivered."""
    return {
        "email_delivery": mailer.smtp_configured(),
        "reason": mailer.unavailable_reason(),
    }
