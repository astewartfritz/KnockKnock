from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from knock_knock.api.auth import KIND_OWNER, require_owner, sign_token
from knock_knock.core.model import Event, GeoFence, DemographicTag
from knock_knock.core.store import EventStore

router = APIRouter(prefix="/api/events", tags=["events"])

_event_store: EventStore | None = None


def init_store(store: EventStore):
    global _event_store
    _event_store = store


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
async def claim_owner(body: ClaimOwnerRequest):
    """
    Issue an owner token for a business/owner identifier.

    Deliberately open, matching the product's no-account portal: the token is
    what scopes subsequent writes, so an owner can only mutate their own
    events rather than anything they can name.
    """
    owner_id = body.owner_id.strip()
    if not owner_id:
        raise HTTPException(status_code=400, detail="Owner ID required")
    return {"owner_id": owner_id, "token": sign_token(owner_id, KIND_OWNER)}


@router.post("/create")
async def create_event(body: CreateEventRequest, owner_id: str = Depends(require_owner)):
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
async def list_my_events(owner_id: str = Depends(require_owner)):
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
async def deactivate_event(event_id: str, owner_id: str = Depends(require_owner)):
    event = _event_store.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.owner_id != owner_id:
        raise HTTPException(status_code=403, detail="Not your event")
    event.is_active = False
    event.updated_at = datetime.now(timezone.utc).isoformat()
    _event_store.save(event)
    return {"event_id": event_id, "status": "deactivated"}
