from __future__ import annotations

import math
from typing import Optional


def interpolate(
    slider: float,
    precision_score: float,
    serendipity_score: float,
    config: Optional[dict] = None,
) -> float:
    """
    Blend precision and serendipity based on the user's slider position.

    - slider = 0.0 : pure precision (safe bet)
    - slider = 0.5 : balanced
    - slider = 1.0 : pure serendipity (surprise me)

    Optional config can include:
        - min_precision_weight: minimum precision contribution (default 0.1)
        - serendipity_floor: minimum serendipity at high slider (default 0.0)
    """
    cfg = config or {}
    min_precision = cfg.get("min_precision_weight", 0.1)

    precision_weight = (1 - slider) * (1 - min_precision) + min_precision
    serendipity_weight = slider

    return precision_weight * precision_score + serendipity_weight * serendipity_score


def safe_bet_threshold(slider: float) -> float:
    """
    Minimum score required for a safe-bet knock.
    Higher slider = lower threshold = more knocks fire.
    """
    return 0.50 - (slider * 0.20)


def serendipity_bonus(
    user_adventure_level: int,
    cluster_adventure_avg: float,
) -> float:
    """
    Bonus for users whose adventure level exceeds their cluster's average.
    These users are ready for more serendipity than their demographic group.
    """
    if cluster_adventure_avg <= 0:
        return 0.0
    ratio = user_adventure_level / cluster_adventure_avg
    if ratio > 1.2:
        return 0.10
    elif ratio > 1.0:
        return 0.05
    return 0.0


def explain_knock(
    event_name: str,
    precision: float,
    serendipity: float,
    slider: float,
    distance_miles: float,
) -> str:
    """Generate the knock's one-line explanation."""
    if slider < 0.2 and precision > 0.6:
        return f"People like you in your area love {event_name}"
    elif slider < 0.5:
        return f"You might like {event_name} — popular nearby"
    elif slider < 0.8:
        return f"Try something different: {event_name} is getting buzz"
    else:
        return f"Not your usual thing, but people like you are curious about {event_name}"
