from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class SignupTier(Enum):
    TIER_1 = "tier_1"       # email + ZIP only, census enrichment
    TIER_2 = "tier_2"       # full 7-question quiz
    TIER_3 = "tier_3"       # hybrid: census + quiz override


class DemographicBracket(Enum):
    AGE_18_24 = "18-24"
    AGE_25_34 = "25-34"
    AGE_35_44 = "35-44"
    AGE_45_54 = "45-54"
    AGE_55_64 = "55-64"
    AGE_65_PLUS = "65+"

    INCOME_UNDER_50K = "under_50k"
    INCOME_50_100K = "50k_100k"
    INCOME_100_150K = "100k_150k"
    INCOME_150_200K = "150k_200k"
    INCOME_OVER_200K = "over_200k"

    FAMILY_SINGLE = "single"
    FAMILY_COUPLE = "couple"
    FAMILY_YOUNG_KIDS = "young_kids"
    FAMILY_TEENS = "teens"
    FAMILY_EMPTY_NEST = "empty_nest"


@dataclass
class UserPreferences:
    categories: list[str] = field(default_factory=lambda: [
        "food", "outdoors", "arts", "music", "sports", "shopping",
        "nightlife", "family", "education", "wellness",
    ])
    price_tier: int = 2           # 1=$ 2=$$ 3=$$$ 4=$$$$
    adventure_level: int = 3     # 1=stick to what I know, 5=try anything
    max_range_miles: int = 10
    # Reachable every day by default — users narrow this themselves. Defaulting
    # to weekends only meant a new signup got no proactive knocks Mon-Fri once
    # the scheduler actually started enforcing this field.
    active_days: list[str] = field(
        default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    )
    active_hours_start: int = 10  # 24h
    active_hours_end: int = 22    # 24h
    has_kids: bool = False
    kids_age_range: str = ""


@dataclass
class CensusEnrichment:
    tract_id: str
    median_income: int
    median_age: float
    population_density: float       # per sq mile
    family_size_avg: float
    education_bachelor_pct: float
    home_ownership_pct: float
    race_diversity_index: float
    pulled_at: str = ""             # ISO timestamp

    def to_dict(self) -> dict:
        return {
            "tract_id": self.tract_id,
            "median_income": self.median_income,
            "median_age": self.median_age,
            "population_density": self.population_density,
            "family_size_avg": self.family_size_avg,
            "education_bachelor_pct": self.education_bachelor_pct,
            "home_ownership_pct": self.home_ownership_pct,
            "race_diversity_index": self.race_diversity_index,
            "pulled_at": self.pulled_at,
        }


@dataclass
class UserProfile:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    email: str = ""
    zip_code: str = ""
    census_tract_id: str = ""
    signup_tier: SignupTier = SignupTier.TIER_1
    # Set the first time someone opens a sign-in link sent to this address.
    email_verified: bool = False

    # Demographics
    age_bracket: str = ""           # DemographicBracket value
    income_tier: int = 0            # 1-5
    family_status: str = ""         # DemographicBracket value

    # Preferences (Tier 2/3)
    preferences: UserPreferences = field(default_factory=UserPreferences)
    serendipity_slider: float = 0.3  # 0.0 = safe, 1.0 = surprise

    # Census enrichment
    census: Optional[CensusEnrichment] = None

    # State
    knocked_recently: list[str] = field(default_factory=list)  # event_ids
    feedback_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "zip_code": self.zip_code,
            "census_tract_id": self.census_tract_id,
            "signup_tier": self.signup_tier.value,
            "email_verified": self.email_verified,
            "age_bracket": self.age_bracket,
            "income_tier": self.income_tier,
            "family_status": self.family_status,
            "preferences": {
                "categories": self.preferences.categories,
                "price_tier": self.preferences.price_tier,
                "adventure_level": self.preferences.adventure_level,
                "max_range_miles": self.preferences.max_range_miles,
                "active_days": self.preferences.active_days,
                "active_hours_start": self.preferences.active_hours_start,
                "active_hours_end": self.preferences.active_hours_end,
                "has_kids": self.preferences.has_kids,
                "kids_age_range": self.preferences.kids_age_range,
            },
            "serendipity_slider": self.serendipity_slider,
            "census": self.census.to_dict() if self.census else None,
            "knocked_recently": self.knocked_recently[-50:],
            "feedback_count": self.feedback_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> UserProfile:
        pref = data.get("preferences", {})
        census_data = data.get("census")
        return cls(
            id=data.get("id", uuid.uuid4().hex[:12]),
            email=data.get("email", ""),
            zip_code=data.get("zip_code", ""),
            census_tract_id=data.get("census_tract_id", ""),
            signup_tier=SignupTier(data.get("signup_tier", "tier_1")),
            email_verified=bool(data.get("email_verified", False)),
            age_bracket=data.get("age_bracket", ""),
            income_tier=data.get("income_tier", 0),
            family_status=data.get("family_status", ""),
            preferences=UserPreferences(
                categories=pref.get("categories", UserPreferences().categories),
                price_tier=pref.get("price_tier", 2),
                adventure_level=pref.get("adventure_level", 3),
                max_range_miles=pref.get("max_range_miles", 10),
                active_days=pref.get("active_days", UserPreferences().active_days),
                active_hours_start=pref.get("active_hours_start", 10),
                active_hours_end=pref.get("active_hours_end", 22),
                has_kids=pref.get("has_kids", False),
                kids_age_range=pref.get("kids_age_range", ""),
            ),
            serendipity_slider=data.get("serendipity_slider", 0.3),
            census=CensusEnrichment(**census_data) if census_data else None,
            knocked_recently=data.get("knocked_recently", []),
            feedback_count=data.get("feedback_count", 0),
            created_at=data.get("created_at", datetime.now(timezone.utc).isoformat()),
            updated_at=data.get("updated_at", datetime.now(timezone.utc).isoformat()),
        )
