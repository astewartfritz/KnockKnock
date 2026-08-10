"""
Contract tests for the JSON API.

Every POST/PATCH endpoint here previously declared bare scalar parameters,
which FastAPI treats as *query* params — so a normal JSON body (what the
frontend sends) returned 422. These tests send JSON bodies exactly like the
frontend does, so a regression to query-param handling fails loudly.
"""

from conftest import GEO_FENCE, auth


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_seed_populates_users_and_events(client):
    resp = client.post("/api/admin/seed", json={"user_count": 5, "event_count": 4})
    assert resp.status_code == 200
    body = resp.json()
    assert body["users_created"] == 5
    assert body["events_created"] == 4

    health = client.get("/api/health").json()
    assert health["users"] == 5
    assert health["events"] == 4


def test_signup_tier1_json_body(client):
    resp = client.post("/api/signup/tier1", json={"email": "t1@knock.test", "zip_code": "90210"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["tier"] == "tier_1"
    assert resp.json()["token"]


def test_signup_tier2_json_body(client):
    resp = client.post("/api/signup/tier2", json={
        "email": "t2@knock.test", "zip_code": "90210",
        "age_bracket": "25-34", "income_tier": 3, "family_status": "couple",
        "preferred_categories": ["food", "music"], "price_tier": 2,
        "adventure_level": 4, "max_range_miles": 10, "has_kids": False,
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["tier"] == "tier_2"


def test_signup_tier3_without_census_tract(client):
    # A ZIP with no tract mapping — this previously raised a NameError
    # referencing an unbound `tract_data`.
    resp = client.post("/api/signup/tier3", json={
        "email": "t3@knock.test", "zip_code": "00000",
        "preferred_categories": ["arts"], "price_tier": 2,
        "adventure_level": 3, "max_range_miles": 10, "has_kids": False,
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["tier"] == "tier_3"
    assert body["enriched"] is False


def test_signup_enriches_from_bundled_census(client, user):
    """A ZIP covered by the bundled ACS sample gets real census enrichment."""
    user_id, headers = user
    profile = client.get(f"/api/signup/profile/{user_id}", headers=headers).json()
    assert profile["census_tract_id"]
    assert profile["census"]["median_income"] > 0
    # Demographics are derived from the tract rather than left blank.
    assert profile["age_bracket"]
    assert profile["income_tier"] > 0


def test_duplicate_email_rejected(client):
    payload = {"email": "dupe@knock.test", "zip_code": "90210"}
    assert client.post("/api/signup/tier1", json=payload).status_code == 200
    assert client.post("/api/signup/tier1", json=payload).status_code == 409


def test_slider_patch_json_body(client, user):
    user_id, headers = user
    resp = client.patch(
        f"/api/signup/profile/{user_id}/slider",
        json={"serendipity_slider": 0.7}, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["serendipity_slider"] == 0.7


def test_create_event_json_body(client, owner):
    _owner_id, headers = owner
    resp = client.post("/api/events/create", json={
        "name": "Test Cafe", "category": "food",
        "geo_fence_points": GEO_FENCE, "tags": ["coffee"],
    }, headers=headers)
    assert resp.status_code == 200, resp.text
    event_id = resp.json()["event_id"]

    detail = client.get(f"/api/events/{event_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Test Cafe"


def test_create_event_requires_geofence(client, owner):
    _owner_id, headers = owner
    resp = client.post("/api/events/create", json={
        "name": "No Fence", "geo_fence_points": [[34.05, -118.25]],
    }, headers=headers)
    assert resp.status_code == 400


def test_list_my_events(client, owner):
    _owner_id, headers = owner
    for name in ("A", "B"):
        client.post("/api/events/create", json={
            "name": name, "geo_fence_points": GEO_FENCE,
        }, headers=headers)
    resp = client.get("/api/events/mine", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["count"] == 2


def test_full_knock_flow(client):
    """Seed → evaluate → send → feedback, all with JSON bodies."""
    client.post("/api/admin/seed", json={"user_count": 10, "event_count": 6})
    signup = client.post("/api/signup/tier2", json={
        "email": "flow@knock.test", "zip_code": "90210",
        "age_bracket": "25-34", "income_tier": 3, "family_status": "single",
        "preferred_categories": ["food", "music", "outdoors"], "price_tier": 2,
        "adventure_level": 3, "max_range_miles": 20, "has_kids": False,
    }).json()
    headers = auth(signup["token"])

    ev = client.post("/api/knocks/evaluate", json={"lat": 34.05, "lng": -118.25}, headers=headers)
    assert ev.status_code == 200, ev.text
    assert ev.json()["candidates_evaluated"] >= 1

    event_id = client.get("/api/events/list", params={"limit": 1}).json()["events"][0]["id"]
    send = client.post("/api/knocks/send", json={"event_id": event_id}, headers=headers)
    assert send.status_code == 200, send.text
    knock_id = send.json()["knock_id"]

    fb = client.post(
        "/api/knocks/feedback",
        json={"knock_id": knock_id, "signal": "saved"}, headers=headers,
    )
    assert fb.status_code == 200, fb.text
    assert fb.json()["signal"] == "saved"


def test_location_update(client, user):
    client.post("/api/admin/seed", json={"user_count": 5, "event_count": 4})
    _user_id, headers = user
    resp = client.post(
        "/api/location/update", json={"lat": 34.05, "lng": -118.25}, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert "knocks" in resp.json()
