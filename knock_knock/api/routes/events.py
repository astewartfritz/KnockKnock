from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from knock_knock.core.model import Event, GeoFence, DemographicTag
from knock_knock.core.store import EventStore

router = APIRouter(prefix="/api/events", tags=["events"])

_event_store: EventStore | None = None


def init_store(store: EventStore):
    global _event_store
    _event_store = store


@router.post("/create")
async def create_event(
    owner_id: str,
    name: str,
    description: str = "",
    category: str = "other",
    price_tier: int = 2,
    location_name: str = "",
    address: str = "",
    geo_fence_points: list[list[float]] | None = None,
    time_start: str = "",
    time_end: str = "",
    repeat: str = "none",
    target_age_brackets: list[str] | None = None,
    target_income_tiers: list[int] | None = None,
    target_family_statuses: list[str] | None = None,
    target_interests: list[str] | None = None,
    tags: list[str] | None = None,
    image_url: str = "",
    website: str = "",
):
    if not name.strip():
        raise HTTPException(status_code=400, detail="Event name required")

    fence_points = geo_fence_points or []
    if len(fence_points) < 3:
        raise HTTPException(status_code=400, detail="Geo-fence needs at least 3 points")

    geo_fence = GeoFence(points=[(p[0], p[1]) for p in fence_points])
    demographic_tag = DemographicTag(
        age_brackets=target_age_brackets or [],
        income_tiers=target_income_tiers or [],
        family_statuses=target_family_statuses or [],
        interests=target_interests or [],
    )

    event = Event(
        owner_id=owner_id,
        name=name,
        description=description,
        category=category,
        price_tier=price_tier,
        location_name=location_name,
        address=address,
        geo_fence=geo_fence,
        time_start=time_start,
        time_end=time_end,
        repeat=repeat,
        target_demographics=demographic_tag,
        tags=tags or [],
        image_url=image_url,
        website=website,
    )

    _event_store.save(event)
    return {"event_id": event.id, "message": "Event created — knocks will start firing."}


@router.get("/list")
async def list_events(category: str = "", owner_id: str = "", limit: int = 50):
    if owner_id:
        events = _event_store.list_by_owner(owner_id)
    else:
        events = _event_store.list_active(category=category, limit=limit)
    return {"events": [e.to_dict() for e in events], "count": len(events)}


@router.get("/{event_id}")
async def get_event(event_id: str):
    event = _event_store.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event.to_dict()


@router.post("/{event_id}/deactivate")
async def deactivate_event(event_id: str):
    event = _event_store.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    event.is_active = False
    event.updated_at = datetime.now(timezone.utc).isoformat()
    _event_store.save(event)
    return {"event_id": event_id, "status": "deactivated"}
