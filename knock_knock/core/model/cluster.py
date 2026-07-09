from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class DemographicCluster:
    """
    A group of users who look alike demographically and behaviorally.
    Built from census data + user profiles — no broker.
    """
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = ""

    # Census-derived fingerprints
    tract_ids: list[str] = field(default_factory=list)
    age_bracket: str = ""             # e.g. "25-34"
    income_tier: int = 0              # 1-5
    family_status: str = ""           # e.g. "couple"
    region: str = ""                  # e.g. "northeast"

    # Behavioral consensus (mined from user feedback)
    preferred_categories: dict[str, float] = field(default_factory=dict)
    preferred_price_tier: float = 2.0
    adventure_level_avg: float = 3.0
    active_hours_peak: int = 19      # 7pm
    active_days_peak: str = "sat"
    serendipity_tolerance_avg: float = 0.3

    # Density
    user_count: int = 0
    knock_count: int = 0
    conversion_count: int = 0
    conversion_rate: float = 0.0

    confidence: float = 0.0           # 0-1, based on user_count
    last_updated: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "tract_ids": self.tract_ids,
            "age_bracket": self.age_bracket,
            "income_tier": self.income_tier,
            "family_status": self.family_status,
            "region": self.region,
            "preferred_categories": self.preferred_categories,
            "preferred_price_tier": self.preferred_price_tier,
            "adventure_level_avg": self.adventure_level_avg,
            "active_hours_peak": self.active_hours_peak,
            "active_days_peak": self.active_days_peak,
            "serendipity_tolerance_avg": self.serendipity_tolerance_avg,
            "user_count": self.user_count,
            "knock_count": self.knock_count,
            "conversion_count": self.conversion_count,
            "conversion_rate": self.conversion_rate,
            "confidence": self.confidence,
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, data: dict) -> DemographicCluster:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
