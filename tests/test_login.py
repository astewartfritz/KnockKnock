"""
Magic-link sign-in.

There was no login at all: the token in a browser's local storage was the only
handle anyone had on their account, so clearing site data orphaned it
permanently. These tests cover the way back in, and the properties that make a
sign-in link safe to email — single use, short lived, and silent about who has
an account.
"""

import io
import logging
import re

import pytest
from fastapi.testclient import TestClient

from conftest import auth
from knock_knock.api.routes import auth as auth_routes
from knock_knock.api.server import create_app
from knock_knock.core.store import LoginTokenStore, UserStore
from knock_knock.core.store.login_store import hash_token


@pytest.fixture(autouse=True)
def _clear_throttles():
    """Rate limit state is process-wide; keep tests independent of each other."""
    auth_routes.reset_rate_limits()
    yield
    auth_routes.reset_rate_limits()


@pytest.fixture
def link_capture():
    """
    The sign-in link is only ever written to the log, never returned, so tests
    read it back from there. Uses its own handler rather than pytest's caplog
    so it doesn't depend on which logging plugins are enabled for a given run.
    """
    buffer = io.StringIO()
    handler = logging.StreamHandler(buffer)
    logger = logging.getLogger("knock_knock")
    logger.addHandler(handler)
    previous = logger.level
    logger.setLevel(logging.INFO)

    def latest_token() -> str:
        found = re.findall(r"token=([A-Za-z0-9_\-]+)", buffer.getvalue())
        assert found, "no sign-in link was logged"
        return found[-1]

    try:
        yield latest_token
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)


def _register(client, email: str = "member@knock.test") -> dict:
    return client.post(
        "/api/signup/tier1", json={"email": email, "zip_code": "90210"}
    ).json()


# ── The token itself ──

def test_token_is_stored_only_as_a_hash(tmp_path):
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    token = store.issue("user-1")
    rows = store._conn.execute("SELECT token_hash FROM login_tokens").fetchall()
    assert rows[0]["token_hash"] != token
    assert rows[0]["token_hash"] == hash_token(token)


def test_token_round_trips_once(tmp_path):
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    token = store.issue("user-1")
    assert store.consume(token) == "user-1"
    assert store.consume(token) is None      # single use


def test_expired_token_is_refused(tmp_path):
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    token = store.issue("user-1", ttl_seconds=-1)
    assert store.consume(token) is None


def test_unknown_token_is_refused(tmp_path):
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    assert store.consume("not-a-real-token") is None
    assert store.consume("") is None


def test_issuing_a_new_link_invalidates_the_previous_one(tmp_path):
    """So a forwarded or stale email stops working once a fresh link is asked for."""
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    first = store.issue("user-1")
    second = store.issue("user-1")
    assert store.consume(first) is None
    assert store.consume(second) == "user-1"


def test_purge_removes_only_unusable_tokens(tmp_path):
    store = LoginTokenStore(db_path=str(tmp_path / "k.db"))
    live = store.issue("user-1")
    store.issue("user-2", ttl_seconds=-1)
    assert store.purge_expired() == 1
    assert store.consume(live) == "user-1"


# ── Requesting a link ──

def test_request_link_does_not_reveal_whether_an_account_exists(client):
    _register(client, "known@knock.test")
    known = client.post("/api/auth/request-link", json={"email": "known@knock.test"})
    unknown = client.post("/api/auth/request-link", json={"email": "nobody@knock.test"})

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def test_link_is_never_returned_in_the_response(client, link_capture):
    _register(client)
    resp = client.post("/api/auth/request-link", json={"email": "member@knock.test"})
    # It reached the log, so it was genuinely issued...
    assert link_capture()
    # ...but anyone who can call the endpoint must not be able to read it.
    assert "token" not in resp.text.lower()


def test_request_link_rejects_a_malformed_address(client):
    assert client.post("/api/auth/request-link", json={"email": "nope"}).status_code == 400


def test_repeat_requests_for_one_address_are_throttled(client, link_capture):
    _register(client)
    client.post("/api/auth/request-link", json={"email": "member@knock.test"})
    first = link_capture()
    # Answered the same way, but no second link is issued.
    client.post("/api/auth/request-link", json={"email": "member@knock.test"})
    assert link_capture() == first


def test_a_client_may_burst_then_is_throttled(client):
    codes = [
        client.post("/api/auth/request-link", json={"email": f"u{i}@knock.test"}).status_code
        for i in range(auth_routes.CLIENT_MAX_PER_MINUTE + 2)
    ]
    assert codes[0] == 200                       # typos shouldn't lock you out
    assert codes[-1] == 429                      # but flooding is stopped


# ── Signing in ──

def test_link_signs_you_in_and_verifies_the_address(client, link_capture):
    signup = _register(client)
    assert client.get("/api/auth/me", headers=auth(signup["token"])).json()["email_verified"] is False

    client.post("/api/auth/request-link", json={"email": "member@knock.test"})
    result = client.post("/api/auth/verify", json={"token": link_capture()}).json()

    assert result["user_id"] == signup["user_id"]
    assert result["email_verified"] is True
    # The session token it hands back is a working one.
    me = client.get("/api/auth/me", headers=auth(result["token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "member@knock.test"


def test_a_used_link_cannot_be_replayed(client, link_capture):
    _register(client)
    client.post("/api/auth/request-link", json={"email": "member@knock.test"})
    token = link_capture()

    assert client.post("/api/auth/verify", json={"token": token}).status_code == 200
    replay = client.post("/api/auth/verify", json={"token": token})
    assert replay.status_code == 400
    assert "expired or already been used" in replay.json()["detail"]


def test_garbage_token_is_refused(client):
    assert client.post("/api/auth/verify", json={"token": "made-up"}).status_code == 400


def test_signing_in_recovers_an_account_after_local_data_is_cleared(client, link_capture):
    """
    The original failure: local storage was the only handle on the account.
    A link brings it back on a device that holds nothing.
    """
    signup = _register(client, "recover@knock.test")
    original_id = signup["user_id"]
    client.patch(
        f"/api/signup/profile/{original_id}/slider",
        json={"serendipity_slider": 0.9}, headers=auth(signup["token"]),
    )

    # New device: no stored token at all.
    client.post("/api/auth/request-link", json={"email": "recover@knock.test"})
    recovered = client.post("/api/auth/verify", json={"token": link_capture()}).json()

    assert recovered["user_id"] == original_id
    profile = client.get(
        f"/api/signup/profile/{original_id}", headers=auth(recovered["token"])
    ).json()
    assert profile["serendipity_slider"] == 0.9      # same account, same settings


def test_session_from_a_link_cannot_reach_another_account(client, link_capture):
    victim = _register(client, "victim@knock.test")
    _register(client, "attacker@knock.test")

    client.post("/api/auth/request-link", json={"email": "attacker@knock.test"})
    attacker = client.post("/api/auth/verify", json={"token": link_capture()}).json()

    resp = client.get(
        f"/api/signup/profile/{victim['user_id']}", headers=auth(attacker["token"])
    )
    assert resp.status_code == 403


def test_verify_is_not_a_get(client):
    """A GET would be spent by mail scanners before the recipient clicked."""
    assert client.get("/api/auth/verify").status_code in (404, 405)


def test_me_requires_a_session(client):
    assert client.get("/api/auth/me").status_code == 401


def test_status_reports_whether_mail_is_configured(client):
    body = client.get("/api/auth/status").json()
    assert body["email_delivery"] is False        # no SMTP configured in tests
    assert "KNOCK_SMTP_HOST" in body["reason"]


def test_deleted_account_cannot_be_signed_into(tmp_path, link_capture):
    """A link outlives the account it points at; redeeming it must not 500."""
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        signup = c.post(
            "/api/signup/tier1", json={"email": "gone@knock.test", "zip_code": "90210"}
        ).json()
        c.post("/api/auth/request-link", json={"email": "gone@knock.test"})
        token = link_capture()

        # Remove the account between the link being sent and it being opened.
        users = UserStore(db_path=str(tmp_path / "knock_knock.db"))
        users._conn.execute("DELETE FROM users WHERE id = ?", (signup["user_id"],))
        users._conn.commit()

        assert c.post("/api/auth/verify", json={"token": token}).status_code == 404
