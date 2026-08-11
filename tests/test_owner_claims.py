"""
Business name ownership.

Claiming used to mint an owner token for any string anyone typed, so names
were squatter-takes-all: type "joes-pizza" and you managed its events. A name
is now bound to the account that claimed it, and only a verified account can
claim one.
"""

from conftest import GEO_FENCE, auth, claim_owner, verify_email
from knock_knock.core.store import OwnerStore


def _account(client, email: str, verified: bool = True) -> dict:
    signup = client.post(
        "/api/signup/tier1", json={"email": email, "zip_code": "90210"}
    ).json()
    if verified:
        verify_email(client, email)
    return signup


# ── The registry ──

def test_first_claim_wins(tmp_path):
    store = OwnerStore(db_path=str(tmp_path / "k.db"))
    assert store.claim("joes-pizza", "user-1")[0] is True

    claimed, existing = store.claim("joes-pizza", "user-2")
    assert claimed is False
    assert existing.user_id == "user-1"


def test_reclaiming_your_own_name_succeeds(tmp_path):
    store = OwnerStore(db_path=str(tmp_path / "k.db"))
    store.claim("joes-pizza", "user-1")
    assert store.claim("joes-pizza", "user-1")[0] is True


def test_release_frees_a_name(tmp_path):
    store = OwnerStore(db_path=str(tmp_path / "k.db"))
    store.claim("joes-pizza", "user-1")
    assert store.release("joes-pizza") is True
    assert store.claim("joes-pizza", "user-2")[0] is True


def test_reassign_moves_a_name(tmp_path):
    store = OwnerStore(db_path=str(tmp_path / "k.db"))
    store.claim("joes-pizza", "user-1")
    moved = store.reassign("joes-pizza", "user-2")
    assert moved.user_id == "user-2"
    assert [c.owner_id for c in store.list_for_user("user-1")] == []
    assert [c.owner_id for c in store.list_for_user("user-2")] == ["joes-pizza"]


# ── Claiming through the API ──

def test_claiming_requires_a_signed_in_account(client):
    resp = client.post("/api/events/claim", json={"owner_id": "joes-pizza"})
    assert resp.status_code == 401


def test_claiming_requires_a_verified_email(client):
    """An unverified address proves nothing, so it can't hold a name."""
    signup = _account(client, "unverified@knock.test", verified=False)
    resp = client.post(
        "/api/events/claim", json={"owner_id": "joes-pizza"}, headers=auth(signup["token"])
    )
    assert resp.status_code == 403
    assert "Verify your email" in resp.json()["detail"]


def test_a_verified_account_can_claim(client):
    signup = _account(client, "verified@knock.test")
    resp = client.post(
        "/api/events/claim", json={"owner_id": "joes-pizza"}, headers=auth(signup["token"])
    )
    assert resp.status_code == 200
    assert resp.json()["owner_id"] == "joes-pizza"
    assert resp.json()["token"]


def test_a_second_account_cannot_take_a_claimed_name(client):
    """The squatting fix: the name is taken, and saying so is the point."""
    claim_owner(client, "joes-pizza", "first@knock.test")

    rival = _account(client, "rival@knock.test")
    resp = client.post(
        "/api/events/claim", json={"owner_id": "joes-pizza"}, headers=auth(rival["token"])
    )
    assert resp.status_code == 409
    assert "already claimed" in resp.json()["detail"]


def test_reclaiming_your_own_name_returns_a_working_token(client):
    signup = _account(client, "again@knock.test")
    first = client.post(
        "/api/events/claim", json={"owner_id": "mine"}, headers=auth(signup["token"])
    ).json()
    client.post("/api/events/create", json={
        "name": "Cafe", "geo_fence_points": GEO_FENCE,
    }, headers=auth(first["token"]))

    # Signing in on another device and claiming again gets a usable token.
    second = client.post(
        "/api/events/claim", json={"owner_id": "mine"}, headers=auth(signup["token"])
    ).json()
    listing = client.get("/api/events/mine", headers=auth(second["token"]))
    assert listing.status_code == 200
    assert listing.json()["count"] == 1


def test_empty_name_is_rejected(client):
    signup = _account(client, "blank@knock.test")
    resp = client.post(
        "/api/events/claim", json={"owner_id": "   "}, headers=auth(signup["token"])
    )
    assert resp.status_code == 400


def test_owned_lists_your_names(client):
    signup = _account(client, "lister@knock.test")
    for name in ("one", "two"):
        client.post("/api/events/claim", json={"owner_id": name}, headers=auth(signup["token"]))

    owned = client.get("/api/events/owned", headers=auth(signup["token"])).json()
    assert {o["owner_id"] for o in owned["owners"]} == {"one", "two"}


def test_owned_requires_a_session(client):
    assert client.get("/api/events/owned").status_code == 401


# ── Revocation ──

def test_releasing_a_name_revokes_its_tokens(client):
    """
    Access should stop when the claim does, rather than lasting until the
    token's own 30-day expiry.
    """
    _owner_id, headers = claim_owner(client, "revoke-me", "revoke@knock.test")
    assert client.get("/api/events/mine", headers=headers).status_code == 200

    assert client.post(
        "/api/admin/owners/release", params={"owner_id": "revoke-me"}
    ).status_code == 200

    after = client.get("/api/events/mine", headers=headers)
    assert after.status_code == 401
    assert "no longer claimed" in after.json()["detail"]


def test_reassigning_a_name_revokes_the_previous_holders_tokens(client):
    _owner_id, headers = claim_owner(client, "moving", "before@knock.test")
    newcomer = _account(client, "after@knock.test")

    assert client.post("/api/admin/owners/reassign", params={
        "owner_id": "moving", "user_id": newcomer["user_id"],
    }).status_code == 200

    assert client.get("/api/events/mine", headers=headers).status_code == 401
    # And the new holder can pick it up.
    fresh = client.post(
        "/api/events/claim", json={"owner_id": "moving"}, headers=auth(newcomer["token"])
    )
    assert fresh.status_code == 200


def test_releasing_an_unclaimed_name_is_a_404(client):
    assert client.post(
        "/api/admin/owners/release", params={"owner_id": "never-claimed"}
    ).status_code == 404


def test_reassigning_to_a_missing_account_is_refused(client):
    claim_owner(client, "somewhere", "somewhere@knock.test")
    assert client.post("/api/admin/owners/reassign", params={
        "owner_id": "somewhere", "user_id": "no-such-user",
    }).status_code == 404


def test_a_forged_owner_token_for_an_unclaimed_name_is_refused(client):
    """A signature alone is no longer enough — the registry has to agree."""
    from knock_knock.api.auth import KIND_OWNER, sign_token
    token = sign_token("never-claimed", KIND_OWNER)
    resp = client.get("/api/events/mine", headers=auth(token))
    assert resp.status_code == 401


def test_admin_can_list_claims(client):
    claim_owner(client, "listed", "listed@knock.test")
    body = client.get("/api/admin/owners").json()
    assert body["count"] == 1
    assert body["owners"][0]["owner_id"] == "listed"
