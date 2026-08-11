from __future__ import annotations

import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from knock_knock.api.auth import (
    KIND_OWNER, require_owner_token, require_user, sign_token,
)
from knock_knock.core.model import Event, GeoFence, DemographicTag
from knock_knock.core.store import EventStore, OwnerStore, UserStore

router = APIRouter(prefix="/api/events", tags=["events"])

# Separates the business name from its claim nonce inside an owner token's
# subject. Not a character a business name may contain.
OWNER_SUBJECT_SEPARATOR = ":"

_event_store: EventStore | None = None
_owner_store: OwnerStore | None = None
_user_store: UserStore | None = None


def init_store(store: EventStore, owner_store: OwnerStore = None, user_store: UserStore = None):
    global _event_store, _owner_store, _user_store
    _event_store = store
    _owner_store = owner_store
    _user_store = user_store


def owner_subject(owner_id: str, nonce: str) -> str:
    """What an owner token is issued against: the name plus the claim it came from."""
    return f"{owner_id}{OWNER_SUBJECT_SEPARATOR}{nonce}"


async def current_owner(details: tuple[str, int] = Depends(require_owner_token)) -> str:
    """
    The authenticated owner, checked against the registry rather than the
    signature alone.

    The token carries the nonce of the claim it was issued under, so a token
    minted before the name was released or handed to someone else is refused
    outright — revoking access doesn't wait out the token's own lifetime. An
    exact match rather than a timestamp comparison, because the token's issue
    time is whole seconds while a claim is not, and that mismatch would let a
    same-second reassignment through.
    """
    subject, _issued_at = details
    owner_id, _, nonce = subject.rpartition(OWNER_SUBJECT_SEPARATOR)
    if not owner_id or not nonce:
        raise HTTPException(status_code=401, detail="Invalid or expired owner token")

    claim = _owner_store.get(owner_id) if _owner_store else None
    if not claim:
        raise HTTPException(
            status_code=401, detail="That business name is no longer claimed. Claim it again."
        )
    if not hmac.compare_digest(nonce, claim.nonce):
        raise HTTPException(
            status_code=401, detail="This access has been revoked. Sign in and claim again."
        )
    return owner_id


class ClaimOwnerRequest(BaseModel):
    owner_id: str


class CreateEventRequest(BaseModel):
    name: str
    description: str = ""
    category: str = "other"
    price_tier: int = 2
    location_name: str = ""
    address: str = ""
    geo_fence_points: list[list[float]] | None = None
    time_start: str = ""
    time_end: str = ""
    repeat: str = "none"
    target_age_brackets: list[str] | None = None
    target_income_tiers: list[int] | None = None
    target_family_statuses: list[str] | None = None
    target_interests: list[str] | None = None
    tags: list[str] | None = None
    image_url: str = ""
    website: str = ""


@router.post("/claim")
async def claim_owner(body: ClaimOwnerRequest, user_id: str = Depends(require_user)):
    """
    Claim a business name, or get a fresh token for one you already hold.

    Claiming used to mint a token for any string anyone typed, so names were
    first-come with nothing behind them. A name is now bound to a verified
    account: whoever proves an email address first holds it, and nobody else
    can get a token for it.
    """
    owner_id = body.owner_id.strip()
    if not owner_id:
        raise HTTPException(status_code=400, detail="Business name required")
    if OWNER_SUBJECT_SEPARATOR in owner_id:
        raise HTTPException(
            status_code=400,
            detail=f"Business names can't contain '{OWNER_SUBJECT_SEPARATOR}'",
        )

    user = _user_store.get(user_id) if _user_store else None
    if not user:
        raise HTTPException(status_code=404, detail="Account not found")
    if not user.email_verified:
        # An unverified address is not evidence of anything, so it cannot be
        # the basis for holding a name.
        raise HTTPException(
            status_code=403,
            detail="Verify your email before claiming a business name. "
                   "Request a sign-in link and open it.",
        )

    claimed, existing = _owner_store.claim(owner_id, user_id)
    if not claimed:
        raise HTTPException(
            status_code=409,
            detail="That business name is already claimed by another account.",
        )

    return {
        "owner_id": owner_id,
        "token": sign_token(owner_subject(owner_id, existing.nonce), KIND_OWNER),
        "claimed_at": existing.claimed_at,
    }


@router.get("/owned")
async def list_owned(user_id: str = Depends(require_user)):
    """Business names this account holds."""
    claims = _owner_store.list_for_user(user_id) if _owner_store else []
    return {"owners": [c.to_dict() for c in claims], "count": len(claims)}


@router.post("/create")
async def create_event(body: CreateEventRequest, owner_id: str = Depends(current_owner)):
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="Event name required")

    fence_points = body.geo_fence_points or []
    if len(fence_points) < 3:
        raise HTTPException(status_code=400, detail="Geo-fence needs at least 3 points")

    geo_fence = GeoFence(points=[(p[0], p[1]) for p in fence_points])
    demographic_tag = DemographicTag(
        age_brackets=body.target_age_brackets or [],
        income_tiers=body.target_income_tiers or [],
        family_statuses=body.target_family_statuses or [],
        interests=body.target_interests or [],
    )

    event = Event(
        owner_id=owner_id,
        name=body.name,
        description=body.description,
        category=body.category,
        price_tier=body.price_tier,
        location_name=body.location_name,
        address=body.address,
        geo_fence=geo_fence,
        time_start=body.time_start,
        time_end=body.time_end,
        repeat=body.repeat,
        target_demographics=demographic_tag,
        tags=body.tags or [],
        image_url=body.image_url,
        website=body.website,
    )

    _event_store.save(event)
    return {"event_id": event.id, "message": "Event created — knocks will start firing."}


@router.get("/list")
async def list_events(category: str = "", limit: int = 50):
    """Public discovery listing of active events."""
    events = _event_store.list_active(category=category, limit=limit)
    return {"events": [e.to_dict() for e in events], "count": len(events)}


@router.get("/mine")
async def list_my_events(owner_id: str = Depends(current_owner)):
    """
    An owner's own events, including inactive ones and performance stats.

    Split out from /list because it exposes per-event knock and conversion
    counts, which used to be readable by passing any owner_id as a query param.
    """
    events = _event_store.list_by_owner(owner_id)
    return {"events": [e.to_dict() for e in events], "count": len(events)}


@router.get("/{event_id}")
async def get_event(event_id: str):
    event = _event_store.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event.to_dict()


@router.post("/{event_id}/deactivate")
async def deactivate_event(event_id: str, owner_id: str = Depends(current_owner)):
    event = _event_store.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.owner_id != owner_id:
        raise HTTPException(status_code=403, detail="Not your event")
    event.is_active = False
    event.updated_at = datetime.now(timezone.utc).isoformat()
    _event_store.save(event)
    return {"event_id": event_id, "status": "deactivated"}
