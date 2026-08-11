from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from knock_knock.api.auth import KIND_USER, require_user, sign_token

from knock_knock.core.model import (
    UserProfile, UserPreferences, SignupTier,
    CensusEnrichment,
)
from knock_knock.core.store import UserStore, TractStore

router = APIRouter(prefix="/api/signup", tags=["signup"])

# Shared stores (set by server.py)
_user_store: UserStore | None = None
_tract_store: TractStore | None = None
_matcher = None


def init_stores(user_store: UserStore, tract_store: TractStore, matcher=None):
    global _user_store, _tract_store, _matcher
    _user_store = user_store
    _tract_store = tract_store
    _matcher = matcher


def _membership_changed():
    """
    Cluster membership depends on user demographics, so a signup or a
    preference edit makes the cached clusters stale. Marking them dirty means
    a new signup is placed in a cluster on their very next request instead of
    waiting for a restart or an admin rebuild.
    """
    if _matcher:
        _matcher.invalidate()


class Tier1Request(BaseModel):
    email: str
    zip_code: str


class Tier2Request(BaseModel):
    email: str
    zip_code: str
    age_bracket: str
    income_tier: int
    family_status: str
    preferred_categories: list[str] | None = None
    price_tier: int = 2
    adventure_level: int = 3
    max_range_miles: int = 10
    has_kids: bool = False


class Tier3Request(BaseModel):
    email: str
    zip_code: str
    age_bracket: str = ""
    income_tier: int = 0
    family_status: str = ""
    preferred_categories: list[str] | None = None
    price_tier: int = 2
    adventure_level: int = 3
    max_range_miles: int = 10
    has_kids: bool = False


class SliderRequest(BaseModel):
    serendipity_slider: float = Field(ge=0.0, le=1.0)


@router.post("/tier1")
async def signup_tier1(body: Tier1Request):
    """Tier 1: email + ZIP, auto-enrich with census data."""
    email = body.email
    zip_code = body.zip_code
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email required")
    if not zip_code or len(zip_code) < 5:
        raise HTTPException(status_code=400, detail="Valid ZIP code required")

    existing = _user_store.get_by_email(email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    # Find census tract(s) for this ZIP
    tract_ids = _user_store.tract_for_zip(zip_code)
    enrichment = None
    age_bracket = ""
    income_tier = 0
    family_status = ""

    if tract_ids and _tract_store:
        tract_data = _tract_store.get_tract(tract_ids[0])
        if tract_data:
            enrichment = CensusEnrichment(
                tract_id=tract_data["tract_id"],
                median_income=tract_data.get("median_income", 0),
                median_age=tract_data.get("median_age", 0),
                population_density=tract_data.get("pop_density", 0),
                family_size_avg=tract_data.get("family_size_avg", 0),
                education_bachelor_pct=tract_data.get("edu_bachelor_pct", 0),
                home_ownership_pct=tract_data.get("home_ownership_pct", 0),
                race_diversity_index=tract_data.get("diversity_index", 0),
                pulled_at=datetime.now(timezone.utc).isoformat(),
            )
            age_bracket = _derive_age_bracket(tract_data.get("median_age", 0))
            income_tier = _derive_income_tier(tract_data.get("median_income", 0))
            family_status = _derive_family_status(tract_data.get("family_size_avg", 0))

    user = UserProfile(
        email=email,
        zip_code=zip_code,
        census_tract_id=tract_ids[0] if tract_ids else "",
        signup_tier=SignupTier.TIER_1,
        age_bracket=age_bracket,
        income_tier=income_tier,
        family_status=family_status,
        census=enrichment,
    )

    _user_store.save(user)
    _membership_changed()
    return {
        "user_id": user.id,
        "token": sign_token(user.id, KIND_USER),
        "tier": "tier_1",
        "enriched": enrichment is not None,
        "message": "Welcome! Fine-tune your preferences for better knocks.",
    }


@router.post("/tier2")
async def signup_tier2(body: Tier2Request):
    """Tier 2: full quiz — user controls everything."""
    email = body.email
    zip_code = body.zip_code
    age_bracket = body.age_bracket
    income_tier = body.income_tier
    family_status = body.family_status
    preferred_categories = body.preferred_categories or ["food", "outdoors", "arts", "music"]

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email required")

    existing = _user_store.get_by_email(email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    preferences = UserPreferences(
        categories=preferred_categories,
        price_tier=body.price_tier,
        adventure_level=body.adventure_level,
        max_range_miles=body.max_range_miles,
        has_kids=body.has_kids,
    )

    user = UserProfile(
        email=email,
        zip_code=zip_code,
        signup_tier=SignupTier.TIER_2,
        age_bracket=age_bracket,
        income_tier=income_tier,
        family_status=family_status,
        preferences=preferences,
    )

    _user_store.save(user)
    _membership_changed()
    return {
        "user_id": user.id,
        "token": sign_token(user.id, KIND_USER),
        "tier": "tier_2",
        "message": "You're all set! Your knocks start now.",
    }


@router.post("/tier3")
async def signup_tier3(body: Tier3Request):
    """Tier 3: census enrichment + user quiz overrides where provided."""
    email = body.email
    zip_code = body.zip_code
    age_bracket = body.age_bracket
    income_tier = body.income_tier
    family_status = body.family_status
    preferred_categories = body.preferred_categories or ["food", "outdoors", "arts", "music"]

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email required")

    existing = _user_store.get_by_email(email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    # Census enrichment first
    tract_ids = _user_store.tract_for_zip(zip_code)
    enrichment = None
    tract_data = None

    if tract_ids and _tract_store:
        tract_data = _tract_store.get_tract(tract_ids[0])
        if tract_data:
            enrichment = CensusEnrichment(
                tract_id=tract_data["tract_id"],
                median_income=tract_data.get("median_income", 0),
                median_age=tract_data.get("median_age", 0),
                population_density=tract_data.get("pop_density", 0),
                family_size_avg=tract_data.get("family_size_avg", 0),
                education_bachelor_pct=tract_data.get("edu_bachelor_pct", 0),
                home_ownership_pct=tract_data.get("home_ownership_pct", 0),
                race_diversity_index=tract_data.get("diversity_index", 0),
                pulled_at=datetime.now(timezone.utc).isoformat(),
            )

    # Use census defaults, then override with user-provided values
    final_age = age_bracket or (
        _derive_age_bracket(tract_data.get("median_age", 0)) if tract_data else ""
    )
    final_income = income_tier if income_tier > 0 else (
        _derive_income_tier(tract_data.get("median_income", 0)) if tract_data else 0
    )
    final_family = family_status or (
        _derive_family_status(tract_data.get("family_size_avg", 0)) if tract_data else ""
    )

    preferences = UserPreferences(
        categories=preferred_categories,
        price_tier=body.price_tier,
        adventure_level=body.adventure_level,
        max_range_miles=body.max_range_miles,
        has_kids=body.has_kids,
    )

    user = UserProfile(
        email=email,
        zip_code=zip_code,
        census_tract_id=tract_ids[0] if tract_ids else "",
        signup_tier=SignupTier.TIER_3,
        age_bracket=final_age,
        income_tier=final_income,
        family_status=final_family,
        preferences=preferences,
        census=enrichment,
    )

    _user_store.save(user)
    _membership_changed()
    return {
        "user_id": user.id,
        "token": sign_token(user.id, KIND_USER),
        "tier": "tier_3",
        "enriched": enrichment is not None,
        "overrides_applied": bool(age_bracket or income_tier or family_status),
        "message": "Your profile is live — census data + your preferences combined.",
    }


def _own_profile(user_id: str, caller_id: str):
    """
    Load a profile, refusing to serve anyone else's.

    These routes return email plus full census enrichment, so without this
    check any known or guessed user_id leaked someone's personal data.
    """
    if user_id != caller_id:
        raise HTTPException(status_code=403, detail="Not your profile")
    user = _user_store.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/profile/{user_id}")
async def get_profile(user_id: str, caller_id: str = Depends(require_user)):
    return _own_profile(user_id, caller_id).to_dict()


@router.patch("/profile/{user_id}/slider")
async def update_slider(
    user_id: str, body: SliderRequest, caller_id: str = Depends(require_user)
):
    user = _own_profile(user_id, caller_id)
    user.serendipity_slider = max(0.0, min(1.0, body.serendipity_slider))
    user.updated_at = datetime.now(timezone.utc).isoformat()
    _user_store.save(user)
    return {"user_id": user.id, "serendipity_slider": user.serendipity_slider}


@router.patch("/profile/{user_id}/preferences")
async def update_preferences(
    user_id: str, preferences: dict, caller_id: str = Depends(require_user)
):
    user = _own_profile(user_id, caller_id)
    for key, value in preferences.items():
        if hasattr(user.preferences, key):
            setattr(user.preferences, key, value)
    user.updated_at = datetime.now(timezone.utc).isoformat()
    _user_store.save(user)
    _membership_changed()
    return {"user_id": user.id, "updated": list(preferences.keys())}


# ── Helpers ──

def _derive_age_bracket(median_age: float) -> str:
    if median_age < 25:
        return "18-24"
    elif median_age < 35:
        return "25-34"
    elif median_age < 45:
        return "35-44"
    elif median_age < 55:
        return "45-54"
    elif median_age < 65:
        return "55-64"
    return "65+"


def _derive_income_tier(median_income: int) -> int:
    if median_income < 50000:
        return 1
    elif median_income < 100000:
        return 2
    elif median_income < 150000:
        return 3
    elif median_income < 200000:
        return 4
    return 5


def _derive_family_status(family_size_avg: float) -> str:
    if family_size_avg < 1.5:
        return "single"
    elif family_size_avg < 2.5:
        return "couple"
    elif family_size_avg < 3.5:
        return "young_kids"
    return "teens"
