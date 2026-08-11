import io
import logging
import re
import tempfile

import pytest
from fastapi.testclient import TestClient

from knock_knock.api.routes import auth as auth_routes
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


def verify_email(client, email: str):
    """
    Take an account through the real sign-in flow so its email is verified.

    Claiming a business name requires a verified address, so fixtures have to
    earn that the same way a person does rather than writing the flag directly.
    """
    auth_routes.reset_rate_limits()      # fixtures create several accounts
    buffer = io.StringIO()
    handler = logging.StreamHandler(buffer)
    logger = logging.getLogger("knock_knock")
    logger.addHandler(handler)
    previous = logger.level
    logger.setLevel(logging.INFO)
    try:
        client.post("/api/auth/request-link", json={"email": email})
        token = re.findall(r"token=([A-Za-z0-9_\-]+)", buffer.getvalue())[-1]
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)

    resp = client.post("/api/auth/verify", json={"token": token})
    assert resp.status_code == 200, resp.text
    return resp.json()


def claim_owner(client, owner_id: str, email: str) -> tuple[str, dict]:
    """Register + verify an account, then claim a business name with it."""
    signup = client.post(
        "/api/signup/tier1", json={"email": email, "zip_code": "90210"}
    ).json()
    verify_email(client, email)
    body = client.post(
        "/api/events/claim", json={"owner_id": owner_id}, headers=auth(signup["token"])
    )
    assert body.status_code == 200, body.text
    return owner_id, auth(body.json()["token"])


@pytest.fixture
def owner(client):
    """A verified account holding a business name: (owner_id, auth headers)."""
    return claim_owner(client, "fixture-biz", "owner@knock.test")
