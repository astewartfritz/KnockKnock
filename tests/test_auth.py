"""
Access-control tests.

Before signed tokens existed, any known or guessed user_id returned that
user's full profile (email + census enrichment), and the owner portal let
anyone manage anyone's events by naming their owner_id.
"""

import os

import pytest
from fastapi.testclient import TestClient

from conftest import GEO_FENCE, auth
from knock_knock.api.auth import KIND_OWNER, KIND_USER, sign_token, verify_token
from knock_knock.api.server import create_app


# ── Token primitives ──

def test_token_roundtrip():
    token = sign_token("user-1", KIND_USER)
    assert verify_token(token, KIND_USER) == "user-1"


def test_tampered_token_rejected():
    token = sign_token("user-1", KIND_USER)
    kind, subject, issued, sig = token.split(".")
    forged = f"{kind}.user-2.{issued}.{sig}"
    assert verify_token(forged, KIND_USER) is None


def test_owner_token_is_not_a_user_token():
    """Kind is signed, so an owner token cannot be replayed as a user token."""
    token = sign_token("biz-1", KIND_OWNER)
    assert verify_token(token, KIND_USER) is None
    assert verify_token(token, KIND_OWNER) == "biz-1"


def test_expired_token_rejected():
    stale = sign_token("user-1", KIND_USER, issued_at=0)
    assert verify_token(stale, KIND_USER) is None


def test_garbage_token_rejected():
    assert verify_token("not-a-token", KIND_USER) is None
    assert verify_token("", KIND_USER) is None


# ── Route protection ──

@pytest.mark.parametrize("method,path,payload", [
    ("get", "/api/signup/profile/whoever", None),
    ("patch", "/api/signup/profile/whoever/slider", {"serendipity_slider": 0.5}),
    ("post", "/api/knocks/evaluate", {"lat": 34.0, "lng": -118.0}),
    ("post", "/api/knocks/send", {"event_id": "x"}),
    ("post", "/api/knocks/feedback", {"knock_id": "x", "signal": "saved"}),
    ("get", "/api/knocks/history/whoever", None),
    ("post", "/api/location/update", {"lat": 34.0, "lng": -118.0}),
    ("get", "/api/events/mine", None),
])
def test_protected_routes_reject_anonymous(client, method, path, payload):
    resp = getattr(client, method)(path, **({"json": payload} if payload else {}))
    assert resp.status_code == 401, f"{path} allowed anonymous access"


def test_cannot_read_another_users_profile(client, user):
    """The original IDOR: someone else's email and census data."""
    victim_id, _ = user
    attacker = client.post("/api/signup/tier1", json={
        "email": "attacker@knock.test", "zip_code": "10001",
    }).json()

    resp = client.get(f"/api/signup/profile/{victim_id}", headers=auth(attacker["token"]))
    assert resp.status_code == 403


def test_cannot_change_another_users_slider(client, user):
    victim_id, _ = user
    attacker = client.post("/api/signup/tier1", json={
        "email": "attacker2@knock.test", "zip_code": "10001",
    }).json()

    resp = client.patch(
        f"/api/signup/profile/{victim_id}/slider",
        json={"serendipity_slider": 1.0}, headers=auth(attacker["token"]),
    )
    assert resp.status_code == 403


def test_cannot_rate_another_users_knock(client, owner):
    """Feedback trains the cluster model, so it must not be forgeable."""
    _owner_id, owner_headers = owner
    event_id = client.post("/api/events/create", json={
        "name": "Target", "geo_fence_points": GEO_FENCE,
    }, headers=owner_headers).json()["event_id"]

    victim = client.post("/api/signup/tier1", json={
        "email": "victim@knock.test", "zip_code": "90210",
    }).json()
    knock_id = client.post(
        "/api/knocks/send", json={"event_id": event_id}, headers=auth(victim["token"]),
    ).json()["knock_id"]

    attacker = client.post("/api/signup/tier1", json={
        "email": "attacker3@knock.test", "zip_code": "10001",
    }).json()
    resp = client.post(
        "/api/knocks/feedback",
        json={"knock_id": knock_id, "signal": "went_disliked"},
        headers=auth(attacker["token"]),
    )
    assert resp.status_code == 403


def test_owner_sees_only_their_own_events(client, owner):
    _owner_id, headers = owner
    client.post("/api/events/create", json={
        "name": "Mine", "geo_fence_points": GEO_FENCE,
    }, headers=headers)

    other = client.post("/api/events/claim", json={"owner_id": "other-biz"}).json()
    listing = client.get("/api/events/mine", headers=auth(other["token"])).json()
    assert listing["count"] == 0


def test_cannot_deactivate_another_owners_event(client, owner):
    _owner_id, headers = owner
    event_id = client.post("/api/events/create", json={
        "name": "Not Yours", "geo_fence_points": GEO_FENCE,
    }, headers=headers).json()["event_id"]

    other = client.post("/api/events/claim", json={"owner_id": "other-biz"}).json()
    resp = client.post(
        f"/api/events/{event_id}/deactivate", headers=auth(other["token"]),
    )
    assert resp.status_code == 403


def test_user_token_cannot_create_events(client, user):
    _user_id, headers = user
    resp = client.post("/api/events/create", json={
        "name": "Sneaky", "geo_fence_points": GEO_FENCE,
    }, headers=headers)
    assert resp.status_code == 401


# ── Admin gating ──

def test_admin_open_without_secret(client):
    """Quick-start stays usable when KNOCK_ADMIN_SECRET is unset."""
    assert client.post("/api/admin/seed", json={"user_count": 2, "event_count": 2}).status_code == 200


def test_admin_requires_secret_when_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOCK_ADMIN_SECRET", "s3cret")
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        assert c.post("/api/admin/seed", json={"user_count": 2, "event_count": 2}).status_code == 403
        assert c.post(
            "/api/admin/seed", json={"user_count": 2, "event_count": 2},
            headers={"X-Admin-Secret": "wrong"},
        ).status_code == 403
        assert c.post(
            "/api/admin/seed", json={"user_count": 2, "event_count": 2},
            headers={"X-Admin-Secret": "s3cret"},
        ).status_code == 200


# ── Public routes stay public ──

def test_public_routes_need_no_auth(client, owner):
    _owner_id, headers = owner
    client.post("/api/events/create", json={
        "name": "Public", "geo_fence_points": GEO_FENCE,
    }, headers=headers)

    assert client.get("/api/health").status_code == 200
    listing = client.get("/api/events/list")
    assert listing.status_code == 200
    event_id = listing.json()["events"][0]["id"]
    assert client.get(f"/api/events/{event_id}").status_code == 200
