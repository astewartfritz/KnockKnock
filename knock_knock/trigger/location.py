from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Optional

from knock_knock.core.model import UserProfile, Event, GeoFence
from knock_knock.core.store.knock_store import KnockStore


class LocationEngine:
    """
    Evaluates geo-fences and determines when a user is near an event.

    Cooldowns are persisted in the KnockStore rather than held in memory, so
    the 7-day anti-spam window is not reset by a restart.
    """

    def __init__(self, knock_store: KnockStore):
        self._store = knock_store

    def set_cooldown(self, user_id: str, event_id: str, hours: int = 168):
        """Set cooldown (default: 7 days) before this user can be knocked for this event again."""
        self._store.set_cooldown(user_id, event_id, hours)

    def is_on_cooldown(self, user_id: str, event_id: str) -> bool:
        """Check if user is still on cooldown for this event."""
        return self._store.is_on_cooldown(user_id, event_id)

    def clear_cooldowns(self, user_id: str):
        """Clear all cooldowns for a user (e.g., when they explicitly request more knocks)."""
        self._store.clear_cooldowns(user_id)

    def check_geo_fence(
        self,
        user_lat: float,
        user_lng: float,
        geo_fence: GeoFence,
    ) -> tuple[bool, float]:
        """
        Check if a user's location is inside a geo-fence.

        Returns:
            (inside, distance_miles)
        """
        if not geo_fence.points:
            return (False, 0.0)

        centroid_lat, centroid_lng = geo_fence.centroid()
        distance = self._haversine(user_lat, user_lng, centroid_lat, centroid_lng)

        if geo_fence.radius_meters > 0:
            inside = distance * 1609.34 <= geo_fence.radius_meters  # miles -> meters
        else:
            inside = self._point_in_polygon(user_lat, user_lng, geo_fence.points)

        return (inside, distance)

    def get_nearby_events(
        self,
        user_lat: float,
        user_lng: float,
        events: list[Event],
        user: UserProfile,
        max_distance_miles: float = 10.0,
    ) -> list[tuple[Event, float]]:
        """
        Return events within range that the user hasn't been knocked for recently.
        """
        results = []
        on_cooldown = self._store.active_cooldown_event_ids(user.id)
        for event in events:
            if not event.geo_fence or not event.is_active:
                continue

            if event.id in on_cooldown:
                continue

            inside, distance = self.check_geo_fence(user_lat, user_lng, event.geo_fence)
            if not inside and distance > max_distance_miles:
                continue

            # Check user's max range preference
            if distance > user.preferences.max_range_miles:
                continue

            results.append((event, distance))

        results.sort(key=lambda x: x[1])  # closest first
        return results

    @staticmethod
    def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Great-circle distance in miles."""
        R = 3958.8  # Earth radius in miles
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = (
            math.sin(dlat / 2) ** 2 +
            math.cos(math.radians(lat1)) *
            math.cos(math.radians(lat2)) *
            math.sin(dlng / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c

    @staticmethod
    def _point_in_polygon(
        lat: float, lng: float,
        polygon: list[tuple[float, float]],
    ) -> bool:
        """Ray-casting algorithm for point-in-polygon."""
        inside = False
        j = len(polygon) - 1
        for i in range(len(polygon)):
            yi, xi = polygon[i]
            yj, xj = polygon[j]
            if ((yi > lng) != (yj > lng)) and \
               (lat < (xj - xi) * (lng - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside


class KnockScheduler:
    """
    Schedules knocks — immediate (geo-triggered) and batched (digest).
    """

    def __init__(self, location_engine: LocationEngine):
        self._location = location_engine

    def should_knock_now(
        self,
        user: UserProfile,
        event: Event,
        distance_miles: float,
    ) -> bool:
        """Check time-based and frequency constraints."""
        # Time check
        now = datetime.now(timezone.utc)
        if user.preferences.active_hours_start <= now.hour <= user.preferences.active_hours_end:
            # Within active hours
            pass
        else:
            return False

        # Day check
        day_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        today = day_names[now.weekday()]
        if user.preferences.active_days and today not in user.preferences.active_days:
            return False

        # Distance check
        if distance_miles > user.preferences.max_range_miles:
            return False

        return True
