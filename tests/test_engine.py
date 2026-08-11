"""
Tests for the pieces that were previously inert or amnesiac: knock/cooldown
persistence, demographic cluster formation, and schedule gating.
"""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from conftest import claim_owner, GEO_FENCE, auth, make_always_reachable
from knock_knock.api.server import create_app
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.core.model import UserProfile, UserPreferences
from knock_knock.trigger.location import KnockScheduler


# ── Persistence across restart ──

def _seeded_client(data_dir):
    app = create_app(data_dir=str(data_dir))
    return TestClient(app)


def test_knocks_and_cooldowns_survive_restart(tmp_path):
    """
    Knocks and cooldowns used to live in in-memory dicts, so a restart wiped
    knock history, all feedback, and the 7-day anti-spam window.
    """
    with _seeded_client(tmp_path) as c:
        _owner_id, owner_headers = claim_owner(c, "persist-biz", "persist-owner@knock.test")
        event_id = c.post("/api/events/create", json={
            "name": "Persisted Cafe", "geo_fence_points": GEO_FENCE,
        }, headers=owner_headers).json()["event_id"]

        signup = c.post("/api/signup/tier1", json={
            "email": "persist@knock.test", "zip_code": "90210",
        }).json()
        headers = auth(signup["token"])
        user_id = signup["user_id"]

        knock_id = c.post(
            "/api/knocks/send", json={"event_id": event_id}, headers=headers,
        ).json()["knock_id"]
        c.post("/api/knocks/feedback",
               json={"knock_id": knock_id, "signal": "saved"}, headers=headers)

    # Fresh app object over the same database — simulates a restart.
    with _seeded_client(tmp_path) as c2:
        history = c2.get(f"/api/knocks/history/{user_id}", headers=headers).json()
        assert history["count"] == 1
        assert history["knocks"][0]["id"] == knock_id
        assert history["knocks"][0]["feedback"] == "saved"

        # And the cooldown is still in force, so no duplicate knock fires.
        evaluated = c2.post(
            "/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25}, headers=headers,
        ).json()
        assert event_id not in [k["event_id"] for k in evaluated["knocks"]]


def test_cooldown_suppresses_repeat_knock(client, user, owner):
    _owner_id, owner_headers = owner
    event_id = client.post("/api/events/create", json={
        "name": "Cooldown Cafe", "geo_fence_points": GEO_FENCE,
    }, headers=owner_headers).json()["event_id"]
    user_id, headers = user
    make_always_reachable(client, user_id, headers)

    first = client.post(
        "/api/location/update", json={"lat": 34.052, "lng": -118.245}, headers=headers,
    ).json()
    assert event_id in [k["event_id"] for k in first["knocks"]]

    # Re-evaluating the same spot no longer surfaces it — the cooldown holds.
    # (Checked via /evaluate rather than a second /location/update, which the
    # rate limiter would reject.)
    again = client.post(
        "/api/knocks/evaluate", json={"lat": 34.052, "lng": -118.245}, headers=headers,
    ).json()
    assert event_id not in [k["event_id"] for k in again["knocks"]]


# ── Cluster formation ──

def test_bundled_census_loads_on_startup(client):
    assert client.get("/api/health").json()["tracts"] > 0


def test_seeding_produces_clusters(client):
    """
    The old cluster key (age x raw income tier x family status) had ~150
    buckets, so no group reached the 3-member minimum and no cluster was
    ever built — the consensus boost silently contributed nothing.
    """
    body = client.post("/api/admin/seed", json={"user_count": 25, "event_count": 6}).json()
    assert body["clusters_built"] > 0

    health = client.get("/api/health").json()
    assert health["clusters"] > 0
    assert health["avg_confidence"] > 0


def test_evaluate_returns_a_cluster_id(client):
    client.post("/api/admin/seed", json={"user_count": 25, "event_count": 6})
    signup = client.post("/api/signup/tier2", json={
        "email": "clustered@knock.test", "zip_code": "90210",
        "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
        "preferred_categories": ["nightlife", "music"], "price_tier": 3,
        "adventure_level": 4, "max_range_miles": 15, "has_kids": False,
    }).json()
    resp = client.post(
        "/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25},
        headers=auth(signup["token"]),
    ).json()
    assert resp["cluster_id"] is not None


def test_income_band_collapses_tiers():
    assert ClusterMatcher.income_band(1) == ClusterMatcher.income_band(2)
    assert ClusterMatcher.income_band(4) == ClusterMatcher.income_band(5)
    assert ClusterMatcher.income_band(2) != ClusterMatcher.income_band(3)


# ── Schedule gating ──

def _user_with_hours(**pref_kwargs) -> UserProfile:
    return UserProfile(email="x@y.z", preferences=UserPreferences(**pref_kwargs))


def test_scheduler_blocks_outside_active_days():
    scheduler = KnockScheduler(location_engine=None)
    today = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][
        datetime.now(timezone.utc).weekday()
    ]
    other_days = [d for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] if d != today]

    blocked = _user_with_hours(active_days=other_days, active_hours_start=0, active_hours_end=23)
    assert scheduler.should_knock_now(blocked, event=None, distance_miles=1.0) is False

    allowed = _user_with_hours(active_days=[today], active_hours_start=0, active_hours_end=23)
    assert scheduler.should_knock_now(allowed, event=None, distance_miles=1.0) is True


def test_scheduler_blocks_beyond_max_range():
    today = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][
        datetime.now(timezone.utc).weekday()
    ]
    scheduler = KnockScheduler(location_engine=None)
    user = _user_with_hours(
        active_days=[today], active_hours_start=0, active_hours_end=23, max_range_miles=5,
    )
    assert scheduler.should_knock_now(user, event=None, distance_miles=50.0) is False


def test_default_active_days_cover_the_whole_week():
    """A new signup should be reachable on a weekday, not just weekends."""
    assert len(UserPreferences().active_days) == 7
