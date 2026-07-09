from __future__ import annotations

import math
from typing import Optional

from knock_knock.core.model import (
    UserProfile, DemographicCluster, Event,
)


def score_knock(
    event: Event,
    user: UserProfile,
    cluster: Optional[DemographicCluster],
    slider: float,          # 0.0 = safe, 1.0 = surprise
    distance_miles: float = 1.0,
) -> tuple[float, float, str]:
    """
    Score an event for a user based on demographic consensus.

    Returns:
        (combined_score, precision_score, explain_text)
    """
    # 1. Category fit between user preferences and event category
    user_cats = set(user.preferences.categories)
    event_cat = event.category
    category_fit = 1.0 if event_cat in user_cats else 0.3

    # 2. Price fit
    price_fit = 1.0 - abs(user.preferences.price_tier - event.price_tier) / 4.0
    price_fit = max(0.0, price_fit)

    # 3. Time fit — check if event is within user's active hours
    time_fit = 0.7  # neutral default
    if event.time_start:
        try:
            from datetime import datetime
            start_hour = datetime.fromisoformat(event.time_start).hour
            if user.preferences.active_hours_start <= start_hour <= user.preferences.active_hours_end:
                time_fit = 1.0
            else:
                time_fit = 0.4
        except Exception:
            pass

    # 4. Geo fit — closer is better
    geo_fit = max(0.0, 1.0 - (distance_miles / user.preferences.max_range_miles))
    if distance_miles > user.preferences.max_range_miles:
        geo_fit *= 0.3  # outside range, penalize heavily

    # 5. Adventure fit
    adventure_fit = user.preferences.adventure_level / 5.0

    # Precision score: what people like you actually do
    precision = (
        0.35 * category_fit +
        0.20 * price_fit +
        0.15 * time_fit +
        0.20 * geo_fit +
        0.10 * adventure_fit
    )

    # Cluster consensus boost (if available)
    cluster_boost = 0.0
    if cluster and cluster.user_count > 0:
        cat_score = cluster.preferred_categories.get(event.category, 0.0)
        cluster_boost = cat_score * 0.15

    precision = min(1.0, precision + cluster_boost)

    # 6. Serendipity score — novelty + adjacent clusters
    novelty = 1.0 - category_fit  # what they haven't tried
    adjacent_score = _adjacent_cluster_match(event, user) * 0.4
    serendipity = 0.6 * novelty + 0.4 * adjacent_score

    # 7. Final score weighted by slider
    if slider < 0.01:
        # Pure precision: safe bet
        combined = precision
        explain = (
            f"Popular with people in {_area_label(user.zip_code)} "
            f"who share your interests"
        )
    elif slider > 0.99:
        # Pure serendipity: full surprise
        combined = serendipity
        explain = f"You haven't tried this yet — people like you are curious about it"
    else:
        combined = (1 - slider) * precision + slider * serendipity
        explain = (
            f"People {_age_label(user.age_bracket)} in your area "
            f"are into this {' — a bit outside your usual' if slider > 0.5 else ''}"
        )

    return (combined, precision, explain.strip())


def _adjacent_cluster_match(event: Event, user: UserProfile) -> float:
    """How well this event fits adjacent (nearby) demographic clusters."""
    # Simplified: if event targets a different age bracket, it's more serendipitous
    age_brackets = [
        "18-24", "25-34", "35-44", "45-54", "55-64", "65+",
    ]
    if not user.age_bracket or user.age_bracket not in age_brackets:
        return 0.3
    user_idx = age_brackets.index(user.age_bracket)
    # Check if event targets adjacent age groups
    target_ages = event.target_demographics.age_brackets
    if not target_ages:
        return 0.5  # no target = neutral
    for ta in target_ages:
        if ta in age_brackets:
            ta_idx = age_brackets.index(ta)
            if abs(ta_idx - user_idx) <= 1:
                return 0.7  # adjacent match
            elif abs(ta_idx - user_idx) <= 2:
                return 0.5  # near-adjacent
    return 0.2  # far from user's demographic


def _age_label(bracket: str) -> str:
    labels = {
        "18-24": "in their 20s",
        "25-34": "in their 20s-30s",
        "35-44": "in their 30s-40s",
        "45-54": "in their 40s-50s",
        "55-64": "in their 50s-60s",
        "65+": "over 65",
    }
    return labels.get(bracket, "your age range")


def _area_label(zip_code: str) -> str:
    return f"the {zip_code[:3]} area" if zip_code else "your area"


def compute_confidence(cluster: DemographicCluster) -> float:
    """Confidence in a cluster's consensus signal (0-1)."""
    if cluster.user_count == 0:
        return 0.0
    base = min(1.0, cluster.user_count / 100)        # 100 users = full confidence
    conversion = min(1.0, cluster.conversion_rate * 2)  # 50%+ conversion = high
    return 0.6 * base + 0.4 * conversion
