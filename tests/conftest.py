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


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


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
