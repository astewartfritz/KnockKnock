import tempfile

import pytest
from fastapi.testclient import TestClient

from knock_knock.api.server import create_app

GEO_FENCE = [[34.05, -118.25], [34.05, -118.24], [34.06, -118.24]]


@pytest.fixture
def client():
    """A TestClient backed by a throwaway on-disk SQLite database."""
    with tempfile.TemporaryDirectory() as data_dir:
        app = create_app(data_dir=data_dir)
        with TestClient(app) as c:
            yield c


ALL_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_always_reachable(client, user_id: str, headers: dict):
    """
    Widen a user's schedule to the whole day.

    The proactive location-update path honours quiet hours, so a test that
    relies on the default 10:00-22:00 window only passes when the suite
    happens to run inside it. Tests that care about knock dispatch set the
    schedule explicitly; tests that care about the schedule itself assert on
    it directly.
    """
    resp = client.patch(
        f"/api/signup/profile/{user_id}/preferences",
        json={"active_hours_start": 0, "active_hours_end": 23, "active_days": ALL_DAYS},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text


@pytest.fixture
def user(client):
    """A signed-up user: (user_id, auth headers)."""
    body = client.post("/api/signup/tier1", json={
        "email": "fixture@knock.test", "zip_code": "90210",
    }).json()
    return body["user_id"], auth(body["token"])


@pytest.fixture
def owner(client):
    """A claimed event owner: (owner_id, auth headers)."""
    body = client.post("/api/events/claim", json={"owner_id": "fixture-biz"}).json()
    return body["owner_id"], auth(body["token"])
