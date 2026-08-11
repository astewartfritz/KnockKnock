"""
Finished events must stop knocking.

Event.time_end and repeat were stored and never enforced — list_active
filtered on is_active alone, so last week's one-off was still a live
candidate on every evaluation.
"""

from datetime import datetime, timedelta, timezone

from conftest import GEO_FENCE, auth, make_always_reachable
from knock_knock.core.model import Event
from knock_knock.core.store import EventStore


def _iso(delta: timedelta) -> str:
    return (datetime.now(timezone.utc) + delta).isoformat()


PAST = timedelta(days=-1)
FUTURE = timedelta(days=1)


# ── The rule itself ──

def test_event_without_an_end_time_never_expires():
    assert Event().is_expired() is False


def test_event_expires_after_its_end_time():
    assert Event(time_end=_iso(PAST)).is_expired() is True
    assert Event(time_end=_iso(FUTURE)).is_expired() is False


def test_recurring_event_does_not_expire_on_one_occurrence():
    """time_end describes an occurrence, not the end of the series."""
    assert Event(time_end=_iso(PAST), repeat="weekly").is_expired() is False
    assert Event(time_end=_iso(PAST), repeat="daily").is_expired() is False
    # 'none' and 'once' are single occurrences and do expire.
    assert Event(time_end=_iso(PAST), repeat="none").is_expired() is True
    assert Event(time_end=_iso(PAST), repeat="once").is_expired() is True


def test_zulu_and_naive_timestamps_are_understood():
    zulu = _iso(PAST).replace("+00:00", "Z")
    naive = (datetime.now(timezone.utc) + PAST).replace(tzinfo=None).isoformat()
    assert Event(time_end=zulu).is_expired() is True
    assert Event(time_end=naive).is_expired() is True


def test_unparseable_end_time_keeps_the_event_running():
    """A malformed date should not silently retire someone's event."""
    assert Event(time_end="next tuesday").is_expired() is False


# ── Store filtering ──

def test_list_active_excludes_finished_events(tmp_path):
    store = EventStore(db_path=str(tmp_path / "k.db"))
    store.save(Event(name="Finished", time_end=_iso(PAST), geo_fence=None))
    store.save(Event(name="Running", time_end=_iso(FUTURE)))
    store.save(Event(name="Open ended"))
    store.save(Event(name="Weekly", time_end=_iso(PAST), repeat="weekly"))

    names = {e.name for e in store.list_active()}
    assert names == {"Running", "Open ended", "Weekly"}

    # Still reachable when explicitly asked for, e.g. for an owner's own view.
    assert len(store.list_active(include_expired=True)) == 4


def test_limit_is_applied_after_expiry_filtering(tmp_path):
    """A page shouldn't come back short because expired events used its slots."""
    store = EventStore(db_path=str(tmp_path / "k.db"))
    for i in range(5):
        store.save(Event(name=f"Finished {i}", time_end=_iso(PAST)))
    for i in range(3):
        store.save(Event(name=f"Running {i}", time_end=_iso(FUTURE)))

    results = store.list_active(limit=3)
    assert len(results) == 3
    assert all(not e.is_expired() for e in results)


def test_search_excludes_finished_events(tmp_path):
    store = EventStore(db_path=str(tmp_path / "k.db"))
    store.save(Event(name="Pizza night", time_end=_iso(PAST)))
    store.save(Event(name="Pizza brunch", time_end=_iso(FUTURE)))
    assert [e.name for e in store.search(query="Pizza")] == ["Pizza brunch"]


# ── End to end ──

def test_finished_event_stops_knocking(client, user, owner):
    _owner_id, owner_headers = owner
    finished = client.post("/api/events/create", json={
        "name": "Finished Cafe", "geo_fence_points": GEO_FENCE, "time_end": _iso(PAST),
    }, headers=owner_headers).json()["event_id"]
    running = client.post("/api/events/create", json={
        "name": "Running Cafe", "geo_fence_points": GEO_FENCE, "time_end": _iso(FUTURE),
    }, headers=owner_headers).json()["event_id"]

    user_id, headers = user
    make_always_reachable(client, user_id, headers)
    knocked = {
        k["event_id"]
        for k in client.post(
            "/api/location/update", json={"lat": 34.052, "lng": -118.245}, headers=headers,
        ).json()["knocks"]
    }
    assert running in knocked
    assert finished not in knocked


def test_finished_event_is_not_publicly_listed_but_still_loads(client, owner):
    _owner_id, owner_headers = owner
    finished = client.post("/api/events/create", json={
        "name": "Gone", "geo_fence_points": GEO_FENCE, "time_end": _iso(PAST),
    }, headers=owner_headers).json()["event_id"]

    listed = {e["id"] for e in client.get("/api/events/list").json()["events"]}
    assert finished not in listed

    # A direct link still resolves — someone may hold a link to it.
    detail = client.get(f"/api/events/{finished}")
    assert detail.status_code == 200
    assert detail.json()["is_expired"] is True


def test_owner_still_sees_their_finished_events(client, owner):
    _owner_id, headers = owner
    client.post("/api/events/create", json={
        "name": "Mine, finished", "geo_fence_points": GEO_FENCE, "time_end": _iso(PAST),
    }, headers=headers)

    mine = client.get("/api/events/mine", headers=headers).json()["events"]
    assert [e["name"] for e in mine] == ["Mine, finished"]
    assert mine[0]["is_expired"] is True
