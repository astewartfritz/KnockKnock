"""
Web Push tests.

The browser-to-push-service handshake cannot run here (it needs a real FCM /
autopush endpoint), so these cover everything on our side of that boundary:
key handling, subscription storage and scoping, delivery bookkeeping, dead
endpoint pruning, and the sweep that reaches users while their app is closed.
The service worker's own push handler is verified separately in a browser.
"""

import base64

import pytest
from fastapi.testclient import TestClient

from conftest import claim_owner, GEO_FENCE, auth, make_always_reachable
from knock_knock.api.server import create_app
from knock_knock.core.store import PushStore
from knock_knock.delivery import PushNotifier, webpush
from knock_knock.delivery.webpush import PushResult

SUBSCRIPTION = {
    "endpoint": "https://push.example.com/endpoint/aaa",
    "keys": {"p256dh": "BExampleClientPublicKey", "auth": "c2VjcmV0MTIzNDU2"},
}


# ── VAPID keys ──

def test_generate_keys_shapes():
    private, public = webpush.generate_keys()
    # Public key is the 65-byte uncompressed P-256 point the browser expects.
    raw = base64.urlsafe_b64decode(public + "=" * (-len(public) % 4))
    assert len(raw) == 65
    assert raw[0] == 0x04
    assert private and "\n" not in private   # single line, env-var friendly


def test_push_unavailable_without_keys(monkeypatch):
    monkeypatch.delenv("KNOCK_VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("KNOCK_VAPID_PRIVATE_KEY", raising=False)
    assert webpush.push_available() is False
    assert "KNOCK_VAPID" in webpush.unavailable_reason()


def test_send_push_reports_unavailable_rather_than_raising(monkeypatch):
    monkeypatch.delenv("KNOCK_VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("KNOCK_VAPID_PRIVATE_KEY", raising=False)
    result = webpush.send_push(SUBSCRIPTION, {"title": "hi"})
    assert result.ok is False
    assert result.error


# ── Subscription storage ──

def test_store_rejects_malformed_subscription(tmp_path):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    assert store.save_subscription("u1", {"endpoint": "", "keys": {}}) is False
    assert store.save_subscription("u1", {"endpoint": "e", "keys": {"p256dh": "x"}}) is False
    assert store.count_for("u1") == 0


def test_resubscribing_same_endpoint_does_not_duplicate(tmp_path):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    store.save_subscription("u1", SUBSCRIPTION)
    assert store.count_for("u1") == 1


def test_subscriptions_are_per_user(tmp_path):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    assert store.count_for("u2") == 0
    assert store.subscribed_user_ids() == ["u1"]


# ── Notifier bookkeeping ──

def test_notifier_prunes_dead_subscription(tmp_path, monkeypatch):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    monkeypatch.setattr(webpush, "push_available", lambda: True)
    # 410 Gone means the browser dropped it; keeping it would retry forever.
    monkeypatch.setattr(
        webpush, "send_push",
        lambda sub, payload, ttl=3600: PushResult(ok=False, status=410, gone=True),
    )

    report = PushNotifier(store).send_payload("u1", {"title": "x"})
    assert report.pruned == 1
    assert store.count_for("u1") == 0


def test_notifier_keeps_subscription_on_transient_failure(tmp_path, monkeypatch):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    monkeypatch.setattr(webpush, "push_available", lambda: True)
    monkeypatch.setattr(
        webpush, "send_push",
        lambda sub, payload, ttl=3600: PushResult(ok=False, status=503, error="unavailable"),
    )

    report = PushNotifier(store).send_payload("u1", {"title": "x"})
    assert report.failed == 1
    assert report.pruned == 0
    assert store.count_for("u1") == 1     # a blip must not lose the device


def test_notifier_reports_sent(tmp_path, monkeypatch):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    monkeypatch.setattr(webpush, "push_available", lambda: True)
    monkeypatch.setattr(
        webpush, "send_push", lambda sub, payload, ttl=3600: PushResult(ok=True, status=201)
    )

    report = PushNotifier(store).send_payload("u1", {"title": "x"})
    assert (report.sent, report.failed) == (1, 0)


def test_notifier_noops_when_push_unconfigured(tmp_path, monkeypatch):
    store = PushStore(db_path=str(tmp_path / "k.db"))
    store.save_subscription("u1", SUBSCRIPTION)
    monkeypatch.setattr(webpush, "push_available", lambda: False)

    report = PushNotifier(store).send_payload("u1", {"title": "x"})
    assert report.sent == 0
    assert report.skipped_reason


# ── Routes ──

def test_public_key_route_is_public(client):
    resp = client.get("/api/push/public-key")
    assert resp.status_code == 200
    assert "public_key" in resp.json()


@pytest.mark.parametrize("method,path", [
    ("post", "/api/push/subscribe"),
    ("post", "/api/push/unsubscribe"),
    ("post", "/api/push/test"),
    ("get", "/api/push/status"),
])
def test_push_routes_require_auth(client, method, path):
    payload = {"endpoint": "e", "keys": {"p256dh": "a", "auth": "b"}}
    kwargs = {"json": payload} if method == "post" else {}
    resp = getattr(client, method)(path, **kwargs)
    assert resp.status_code == 401


def test_subscribe_and_status(client, user):
    _user_id, headers = user
    resp = client.post("/api/push/subscribe", json=SUBSCRIPTION, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["subscriptions"] == 1

    status = client.get("/api/push/status", headers=headers).json()
    assert status["subscriptions"] == 1


def test_subscribe_rejects_missing_keys(client, user):
    _user_id, headers = user
    resp = client.post(
        "/api/push/subscribe",
        json={"endpoint": "https://push.example.com/x", "keys": {}},
        headers=headers,
    )
    assert resp.status_code == 400


def test_cannot_unsubscribe_another_users_endpoint(client, user):
    _victim_id, victim_headers = user
    client.post("/api/push/subscribe", json=SUBSCRIPTION, headers=victim_headers)

    attacker = client.post("/api/signup/tier1", json={
        "email": "pushattacker@knock.test", "zip_code": "10001",
    }).json()
    resp = client.post(
        "/api/push/unsubscribe",
        json={"endpoint": SUBSCRIPTION["endpoint"]},
        headers=auth(attacker["token"]),
    )
    assert resp.status_code == 404
    # The victim's device is untouched.
    assert client.get("/api/push/status", headers=victim_headers).json()["subscriptions"] == 1


def test_unsubscribe_all_for_self(client, user):
    _user_id, headers = user
    client.post("/api/push/subscribe", json=SUBSCRIPTION, headers=headers)
    resp = client.post("/api/push/unsubscribe", json={}, headers=headers)
    assert resp.json()["subscriptions"] == 0


def test_test_push_requires_a_subscription(client, user):
    _user_id, headers = user
    assert client.post("/api/push/test", headers=headers).status_code == 400


# ── Location capture and the sweep ──

def test_location_update_records_last_known_position(tmp_path, monkeypatch):
    monkeypatch.setattr(webpush, "push_available", lambda: True)
    monkeypatch.setattr(
        webpush, "send_push", lambda sub, payload, ttl=3600: PushResult(ok=True, status=201)
    )
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        c.post("/api/admin/seed", json={"user_count": 5, "event_count": 4})
        signup = c.post("/api/signup/tier1", json={
            "email": "loc@knock.test", "zip_code": "90210",
        }).json()
        headers = auth(signup["token"])
        c.post("/api/location/update", json={"lat": 34.05, "lng": -118.25}, headers=headers)

        store = PushStore(db_path=str(tmp_path / "knock_knock.db"))
        assert store.get_location(signup["user_id"]) is not None


def test_sweep_pushes_to_subscribed_users_with_a_recent_location(tmp_path, monkeypatch):
    """
    The sweep is what makes push proactive: knock evaluation is otherwise
    driven by the client posting its location, which stops when the app closes.
    """
    sent: list[dict] = []
    monkeypatch.setattr(webpush, "push_available", lambda: True)

    def fake_send(subscription, payload, ttl=3600):
        sent.append(payload)
        return PushResult(ok=True, status=201)

    monkeypatch.setattr(webpush, "send_push", fake_send)

    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        _owner_id, owner_headers = claim_owner(c, "sweep-biz", "sweep-owner@knock.test")
        c.post("/api/events/create", json={
            "name": "Sweep Cafe", "category": "food", "geo_fence_points": GEO_FENCE,
        }, headers=owner_headers)

        signup = c.post("/api/signup/tier1", json={
            "email": "sweep@knock.test", "zip_code": "90210",
        }).json()
        headers = auth(signup["token"])
        make_always_reachable(c, signup["user_id"], headers)
        c.post("/api/push/subscribe", json=SUBSCRIPTION, headers=headers)

        # Record a position, then clear cooldowns so the sweep can re-knock.
        c.post("/api/location/update", json={"lat": 34.052, "lng": -118.249}, headers=headers)
        sent.clear()
        from knock_knock.core.store import KnockStore
        KnockStore(db_path=str(tmp_path / "knock_knock.db")).clear_cooldowns(signup["user_id"])

        result = c.post("/api/admin/sweep").json()
        assert result["users_swept"] == 1
        assert result["pushes_sent"] >= 1
        assert any(p.get("type") == "knock" and p.get("event_id") for p in sent)


def test_sweep_skips_users_without_a_subscription(tmp_path, monkeypatch):
    monkeypatch.setattr(webpush, "push_available", lambda: True)
    monkeypatch.setattr(
        webpush, "send_push", lambda sub, payload, ttl=3600: PushResult(ok=True, status=201)
    )
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        c.post("/api/admin/seed", json={"user_count": 5, "event_count": 4})
        signup = c.post("/api/signup/tier1", json={
            "email": "nosub@knock.test", "zip_code": "90210",
        }).json()
        c.post("/api/location/update", json={"lat": 34.05, "lng": -118.25},
               headers=auth(signup["token"]))

        assert c.post("/api/admin/sweep").json()["users_swept"] == 0


def test_sweep_requires_admin(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOCK_ADMIN_SECRET", "s3cret")
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        assert c.post("/api/admin/sweep").status_code == 403
        assert c.post(
            "/api/admin/sweep", headers={"X-Admin-Secret": "s3cret"}
        ).status_code == 200
