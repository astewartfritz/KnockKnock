"""
Cluster learning has to survive a restart.

Clusters used to live only in ClusterMatcher._clusters, an in-memory dict
rebuilt from user rows on boot, so every category weight and conversion count
the trainer accumulated was discarded. They are now a derived view over the
user table and the knock log — both on disk — with a stable id per group so
history reattaches to the cluster it belongs to.
"""

from fastapi.testclient import TestClient

from conftest import claim_owner, GEO_FENCE, auth, make_always_reachable
from knock_knock.api.server import create_app
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.core.store import KnockStore, UserStore


# ── Stable identity ──

def test_cluster_id_is_stable_for_a_key():
    a = ClusterMatcher.cluster_id_for("25-34", 2)
    b = ClusterMatcher.cluster_id_for("25-34", 2)
    assert a == b
    assert a != ClusterMatcher.cluster_id_for("35-44", 2)
    assert a != ClusterMatcher.cluster_id_for("25-34", 3)


def test_cluster_id_does_not_leak_demographics():
    """The id appears in API responses, so it should not spell out the key."""
    cid = ClusterMatcher.cluster_id_for("25-34", 3)
    assert "25-34" not in cid
    assert len(cid) == 8


def test_cluster_ids_survive_a_rebuild(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        c.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
        before = sorted(x["id"] for x in _clusters(c))
        c.post("/api/admin/rebuild-clusters")
        after = sorted(x["id"] for x in _clusters(c))
    assert before == after
    assert before


def _clusters(client) -> list[dict]:
    return client.get("/api/admin/clusters").json()["clusters"]


# ── Learning survives a restart ──

def _seed_and_teach(c, email: str, signal: str = "went_liked"):
    """Seed users, dispatch a knock to a clustered user, and rate it."""
    c.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
    _owner_id, owner_headers = claim_owner(c, "memory-biz", "memory-owner@knock.test")
    event_id = c.post("/api/events/create", json={
        "name": "Memory Cafe", "category": "food", "geo_fence_points": GEO_FENCE,
    }, headers=owner_headers).json()["event_id"]

    signup = c.post("/api/signup/tier2", json={
        "email": email, "zip_code": "90210",
        "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
        "preferred_categories": ["nightlife", "music"], "price_tier": 3,
        "adventure_level": 4, "max_range_miles": 20, "has_kids": False,
    }).json()
    headers = auth(signup["token"])

    knock = c.post("/api/knocks/send", json={"event_id": event_id}, headers=headers).json()
    c.post("/api/knocks/feedback",
           json={"knock_id": knock["knock_id"], "signal": signal}, headers=headers)
    return signup["user_id"], headers, event_id


def test_learning_survives_restart(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        _seed_and_teach(c, "memory@knock.test")
        before = {x["id"]: x for x in _clusters(c)}
        taught = [x for x in before.values() if x["knock_count"] > 0]
        assert taught, "expected at least one cluster to have recorded a knock"
        cid = taught[0]["id"]

    # Fresh app object over the same database — a restart.
    with TestClient(create_app(data_dir=str(tmp_path))) as c2:
        after = {x["id"]: x for x in _clusters(c2)}
        assert cid in after, "the cluster's id changed across a restart"
        assert after[cid]["knock_count"] == before[cid]["knock_count"]
        assert after[cid]["conversion_count"] == before[cid]["conversion_count"]
        assert after[cid]["conversion_rate"] == before[cid]["conversion_rate"]


def test_category_weight_survives_restart(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        _seed_and_teach(c, "weights@knock.test")
        before = {x["id"]: x["preferred_categories"] for x in _clusters(c)}
        cid = next(
            x["id"] for x in _clusters(c) if x["knock_count"] > 0
        )
        food_before = before[cid].get("food", 0.0)

    with TestClient(create_app(data_dir=str(tmp_path))) as c2:
        after = {x["id"]: x["preferred_categories"] for x in _clusters(c2)}
        assert after[cid].get("food", 0.0) == food_before


def test_a_like_raises_the_category_weight(tmp_path):
    """The learned nudge is real, not just preserved."""
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        c.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
        _owner_id, owner_headers = claim_owner(c, "nudge-biz", "nudge-owner@knock.test")
        event_id = c.post("/api/events/create", json={
            "name": "Nudge Cafe", "category": "food", "geo_fence_points": GEO_FENCE,
        }, headers=owner_headers).json()["event_id"]

        signup = c.post("/api/signup/tier2", json={
            "email": "nudge@knock.test", "zip_code": "90210",
            "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
            "preferred_categories": ["nightlife"], "price_tier": 3,
            "adventure_level": 4, "max_range_miles": 20, "has_kids": False,
        }).json()
        headers = auth(signup["token"])

        cid = c.post("/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25},
                     headers=headers).json()["cluster_id"]
        before = {x["id"]: x for x in _clusters(c)}[cid]["preferred_categories"].get("food", 0.0)

        knock = c.post("/api/knocks/send", json={"event_id": event_id}, headers=headers).json()
        c.post("/api/knocks/feedback",
               json={"knock_id": knock["knock_id"], "signal": "went_liked"}, headers=headers)

        after = {x["id"]: x for x in _clusters(c)}[cid]["preferred_categories"].get("food", 0.0)
        assert after > before


def test_a_rejection_lowers_the_category_weight(tmp_path):
    """
    The old in-place trainer only ever nudged upward on a like; deriving the
    signal from feedback_value means dislikes count too.
    """
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        c.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
        _owner_id, owner_headers = claim_owner(c, "reject-biz", "reject-owner@knock.test")
        event_id = c.post("/api/events/create", json={
            "name": "Reject Cafe", "category": "food", "geo_fence_points": GEO_FENCE,
        }, headers=owner_headers).json()["event_id"]

        signup = c.post("/api/signup/tier2", json={
            "email": "reject@knock.test", "zip_code": "90210",
            "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
            "preferred_categories": ["food", "nightlife"], "price_tier": 3,
            "adventure_level": 4, "max_range_miles": 20, "has_kids": False,
        }).json()
        headers = auth(signup["token"])

        cid = c.post("/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25},
                     headers=headers).json()["cluster_id"]
        before = {x["id"]: x for x in _clusters(c)}[cid]["preferred_categories"].get("food", 0.0)

        knock = c.post("/api/knocks/send", json={"event_id": event_id}, headers=headers).json()
        c.post("/api/knocks/feedback",
               json={"knock_id": knock["knock_id"], "signal": "went_disliked"}, headers=headers)

        after = {x["id"]: x for x in _clusters(c)}[cid]["preferred_categories"].get("food", 0.0)
        assert after < before


# ── Dormancy ──

def test_dormant_cluster_revives_with_its_history(tmp_path):
    """
    A group that falls under the member minimum stops being served, but its
    knocks keep its stable id — so when it grows back the memory returns.
    """
    db = str(tmp_path / "knock_knock.db")
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        _seed_and_teach(c, "dormant@knock.test")
        taught = [x for x in _clusters(c) if x["knock_count"] > 0][0]
        cid, knock_count = taught["id"], taught["knock_count"]
        age, band = taught["age_bracket"], ClusterMatcher.income_band(taught["income_tier"])

    # Empty the group out by clearing its members' age bracket, which is what
    # decides placement. Remember exactly who was moved so the restore is
    # symmetric rather than depending on how the seed happened to fall.
    users = UserStore(db_path=db)
    demoted: list[str] = []
    for u in users.all_users():
        if u.age_bracket == age and ClusterMatcher.income_band(u.income_tier) == band:
            u.age_bracket = ""
            users.save(u)
            demoted.append(u.id)
    assert len(demoted) >= ClusterMatcher.MIN_CLUSTER_MEMBERS

    with TestClient(create_app(data_dir=str(tmp_path))) as c2:
        assert cid not in {x["id"] for x in _clusters(c2)}, "dormant cluster still served"
        # Its learning is untouched on disk while it sits dormant.
        assert KnockStore(db_path=db).cluster_totals()[cid]["knock_count"] == knock_count

    for user_id in demoted:
        u = users.get(user_id)
        u.age_bracket = age
        users.save(u)

    with TestClient(create_app(data_dir=str(tmp_path))) as c3:
        revived = {x["id"]: x for x in _clusters(c3)}
        assert cid in revived, "cluster did not revive under its original id"
        assert revived[cid]["knock_count"] == knock_count


# ── Freshness ──

def test_new_signup_is_clustered_without_a_restart(client):
    """
    Clusters used to be built only at startup and by the admin endpoint, so a
    new user got no cluster until someone restarted the server.
    """
    client.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
    signup = client.post("/api/signup/tier2", json={
        "email": "fresh@knock.test", "zip_code": "90210",
        "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
        "preferred_categories": ["music"], "price_tier": 3,
        "adventure_level": 4, "max_range_miles": 20, "has_kids": False,
    }).json()

    resp = client.post("/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25},
                       headers=auth(signup["token"])).json()
    assert resp["cluster_id"] is not None


def test_user_count_reflects_a_new_member_immediately(client):
    client.post("/api/admin/seed", json={"user_count": 25, "event_count": 4})
    # Target a cluster that actually formed — seeded income tiers are jittered,
    # so which keys reach the member minimum varies run to run.
    target = _clusters(client)[0]
    before = target["user_count"]

    client.post("/api/signup/tier2", json={
        "email": "counted@knock.test", "zip_code": "90210",
        "age_bracket": target["age_bracket"], "income_tier": target["income_tier"],
        "family_status": "single", "preferred_categories": ["music"], "price_tier": 3,
        "adventure_level": 4, "max_range_miles": 20, "has_kids": False,
    })

    after = {x["id"]: x["user_count"] for x in _clusters(client)}
    assert after[target["id"]] == before + 1
