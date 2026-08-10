from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from knock_knock.api.auth import require_user
from knock_knock.core.store import PushStore
from knock_knock.delivery import PushNotifier, webpush

router = APIRouter(prefix="/api/push", tags=["push"])

_push_store: PushStore | None = None
_notifier: PushNotifier | None = None


def init(push_store: PushStore, notifier: PushNotifier):
    global _push_store, _notifier
    _push_store = push_store
    _notifier = notifier


class SubscribeRequest(BaseModel):
    # The browser's PushSubscription, serialized via subscription.toJSON().
    endpoint: str
    keys: dict


class UnsubscribeRequest(BaseModel):
    endpoint: str = ""


@router.get("/public-key")
async def get_public_key():
    """
    The applicationServerKey the browser needs to subscribe.

    Public by design — it is the public half of the VAPID pair, and the client
    needs it before it has anything else.
    """
    return {
        "public_key": webpush.public_key(),
        "available": webpush.push_available(),
        "reason": webpush.unavailable_reason(),
    }


@router.get("/status")
async def push_status(user_id: str = Depends(require_user)):
    return {
        "available": webpush.push_available(),
        "reason": webpush.unavailable_reason(),
        "subscriptions": _push_store.count_for(user_id),
    }


@router.post("/subscribe")
async def subscribe(body: SubscribeRequest, user_id: str = Depends(require_user)):
    saved = _push_store.save_subscription(
        user_id, {"endpoint": body.endpoint, "keys": body.keys}
    )
    if not saved:
        raise HTTPException(
            status_code=400, detail="Subscription must include endpoint and p256dh/auth keys"
        )
    return {
        "subscribed": True,
        "subscriptions": _push_store.count_for(user_id),
        "available": webpush.push_available(),
    }


@router.post("/unsubscribe")
async def unsubscribe(body: UnsubscribeRequest, user_id: str = Depends(require_user)):
    """Drop one endpoint, or every endpoint for this user when none is given."""
    if body.endpoint:
        # Scoped to the caller so one user cannot unsubscribe another's browser.
        owned = {s["endpoint"] for s in _push_store.subscriptions_for(user_id)}
        if body.endpoint not in owned:
            raise HTTPException(status_code=404, detail="Subscription not found")
        _push_store.delete_subscription(body.endpoint)
        removed = 1
    else:
        removed = _push_store.delete_all_for(user_id)

    return {"unsubscribed": removed, "subscriptions": _push_store.count_for(user_id)}


@router.post("/test")
async def send_test(user_id: str = Depends(require_user)):
    """Send a test notification to the caller's own devices."""
    if _push_store.count_for(user_id) == 0:
        raise HTTPException(status_code=400, detail="No push subscriptions registered")

    report = _notifier.send_payload(user_id, {
        "type": "test",
        "title": "Knock knock",
        "body": "Push notifications are working.",
        "url": "/feed",
    })
    return report.to_dict()
