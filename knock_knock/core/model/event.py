from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class EventCategory(Enum):
    FOOD = "food"
    OUTDOORS = "outdoors"
    ARTS = "arts"
    MUSIC = "music"
    SPORTS = "sports"
    SHOPPING = "shopping"
    NIGHTLIFE = "nightlife"
    FAMILY = "family"
    EDUCATION = "education"
    WELLNESS = "wellness"
    OTHER = "other"


def _parse_iso(value: str) -> Optional[datetime]:
    """
    Parse an ISO 8601 timestamp, tolerating a trailing 'Z' and a missing
    timezone. Naive values are read as UTC so comparisons never raise.
    """
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


@dataclass
class GeoFence:
    """Polygon defined by lat/lng points (closed ring)."""
    points: list[tuple[float, float]]  # (lat, lng)
    radius_meters: float = 0.0         # 0 = use polygon, >0 = circular buffer

    def centroid(self) -> tuple[float, float]:
        lat = sum(p[0] for p in self.points) / len(self.points)
        lng = sum(p[1] for p in self.points) / len(self.points)
        return (lat, lng)

    def to_dict(self) -> dict:
        return {
            "points": self.points,
            "radius_meters": self.radius_meters,
        }

    @classmethod
    def from_dict(cls, data: dict) -> GeoFence:
        return cls(
            points=[tuple(p) for p in data.get("points", [])],
            radius_meters=data.get("radius_meters", 0.0),
        )


@dataclass
class DemographicTag:
    age_brackets: list[str] = field(default_factory=list)
    income_tiers: list[int] = field(default_factory=list)
    family_statuses: list[str] = field(default_factory=list)
    interests: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "age_brackets": self.age_brackets,
            "income_tiers": self.income_tiers,
            "family_statuses": self.family_statuses,
            "interests": self.interests,
        }

    @classmethod
    def from_dict(cls, data: dict) -> DemographicTag:
        return cls(
            age_brackets=data.get("age_brackets", []),
            income_tiers=data.get("income_tiers", []),
            family_statuses=data.get("family_statuses", []),
            interests=data.get("interests", []),
        )


@dataclass
class Event:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    owner_id: str = ""
    name: str = ""
    description: str = ""
    category: str = "other"         # EventCategory value
    price_tier: int = 2             # 1-4
    location_name: str = ""
    address: str = ""
    geo_fence: Optional[GeoFence] = None
    time_start: str = ""            # ISO datetime
    time_end: str = ""              # ISO datetime
    repeat: str = ""                # "none" | "daily" | "weekly" | "monthly"
    target_demographics: DemographicTag = field(default_factory=DemographicTag)
    tags: list[str] = field(default_factory=list)
    image_url: str = ""
    website: str = ""

    # Stats
    knock_count: int = 0
    conversion_count: int = 0
    is_active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def conversion_rate(self) -> float:
        if self.knock_count == 0:
            return 0.0
        return self.conversion_count / self.knock_count

    def is_expired(self, now: Optional[datetime] = None) -> bool:
        """
        Whether this event has finished and should stop firing knocks.

        A recurring event never expires on its end time — that timestamp
        describes one occurrence, not the series. An event with no end time is
        open-ended. Anything unparseable is treated as still running, since a
        malformed date should not silently retire an owner's event.
        """
        if not self.time_end:
            return False
        if self.repeat and self.repeat not in ("none", "once"):
            return False

        end = _parse_iso(self.time_end)
        if end is None:
            return False
        return end < (now or datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "price_tier": self.price_tier,
            "location_name": self.location_name,
            "address": self.address,
            "geo_fence": self.geo_fence.to_dict() if self.geo_fence else None,
            "time_start": self.time_start,
            "time_end": self.time_end,
            "repeat": self.repeat,
            "target_demographics": self.target_demographics.to_dict(),
            "tags": self.tags,
            "image_url": self.image_url,
            "website": self.website,
            "knock_count": self.knock_count,
            "conversion_count": self.conversion_count,
            "is_active": self.is_active,
            "is_expired": self.is_expired(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Event:
        return cls(
            id=data.get("id", uuid.uuid4().hex[:12]),
            owner_id=data.get("owner_id", ""),
            name=data.get("name", ""),
            description=data.get("description", ""),
            category=data.get("category", "other"),
            price_tier=data.get("price_tier", 2),
            location_name=data.get("location_name", ""),
            address=data.get("address", ""),
            geo_fence=GeoFence.from_dict(data["geo_fence"]) if data.get("geo_fence") else None,
            time_start=data.get("time_start", ""),
            time_end=data.get("time_end", ""),
            repeat=data.get("repeat", "none"),
            target_demographics=DemographicTag.from_dict(data.get("target_demographics", {})),
            tags=data.get("tags", []),
            image_url=data.get("image_url", ""),
            website=data.get("website", ""),
            knock_count=data.get("knock_count", 0),
            conversion_count=data.get("conversion_count", 0),
            is_active=data.get("is_active", True),
            created_at=data.get("created_at", datetime.now(timezone.utc).isoformat()),
            updated_at=data.get("updated_at", datetime.now(timezone.utc).isoformat()),
        )
