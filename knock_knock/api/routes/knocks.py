from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from knock_knock.api.auth import require_user
from knock_knock.core.store import UserStore, EventStore
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.core.engine.scorer import score_knock, compute_confidence
from knock_knock.core.engine.slider import safe_bet_threshold, explain_knock
from knock_knock.delivery.push import KnockDeliverer
from knock_knock.trigger.location import LocationEngine, KnockScheduler
from knock_knock.core.rl import FeedbackTrainer, ingest_feedback

router = APIRouter(prefix="/api/knocks", tags=["knocks"])

# Shared dependencies
_user_store: UserStore | None = None
_event_store: EventStore | None = None
_matcher: ClusterMatcher | None = None
_deliverer: KnockDeliverer | None = None
_location_engine: LocationEngine | None = None
_scheduler: KnockScheduler | None = None
_trainer: FeedbackTrainer | None = None


def init(
    user_store: UserStore,
    event_store: EventStore,
    matcher: ClusterMatcher,
    deliverer: KnockDeliverer,
    location_engine: LocationEngine,
    scheduler: KnockScheduler,
    trainer: FeedbackTrainer,
):
    global _user_store, _event_store, _matcher, _deliverer
    global _location_engine, _scheduler, _trainer
    _user_store = user_store
    _event_store = event_store
    _matcher = matcher
    _deliverer = deliverer
    _location_engine = location_engine
    _scheduler = scheduler
    _trainer = trainer


# The caller's identity comes from the bearer token, never from the request
# body — otherwise anyone could evaluate, dispatch, or rate knocks as any user.
class EvaluateRequest(BaseModel):
    lat: float = 0.0
    lng: float = 0.0


class SendKnockRequest(BaseModel):
    event_id: str
    triggered_by: str = "geo_fence"
    channel: str = "push"


class FeedbackRequest(BaseModel):
    knock_id: str
    signal: str


@router.post("/evaluate")
async def evaluate_knocks(body: EvaluateRequest, user_id: str = Depends(require_user)):
    """
    Evaluate all nearby events for a user and return scored knocks.
    Triggered by location update or manual refresh.
    """
    lat, lng = body.lat, body.lng
    user = _user_store.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    active_events = _event_store.list_active(limit=200)
    cluster = _matcher.match_user(user)

    # Find nearby events via geo-fence
    nearby = _location_engine.get_nearby_events(
        lat, lng, active_events, user,
        max_distance_miles=user.preferences.max_range_miles,
    )

    scored_knocks = []
    for event, distance in nearby:
        combined, precision, explain = score_knock(
            event, user, cluster,
            slider=user.serendipity_slider,
            distance_miles=distance,
        )

        threshold = safe_bet_threshold(user.serendipity_slider)
        if combined < threshold:
            continue  # below threshold, don't knock

        scored_knocks.append({
            "event_id": event.id,
            "event_name": event.name,
            "category": event.category,
            "distance_miles": round(distance, 1),
            "score": round(combined, 3),
            "precision": round(precision, 3),
            "explain": explain,
        })

    scored_knocks.sort(key=lambda x: x["score"], reverse=True)
    return {
        "user_id": user_id,
        "knocks": scored_knocks[:5],     # top 5
        "candidates_evaluated": len(nearby),
        "above_threshold": len(scored_knocks),
        "cluster_id": cluster.id if cluster else None,
    }


@router.post("/send")
async def send_knock(body: SendKnockRequest, user_id: str = Depends(require_user)):
    """
    Manually or automatically send a specific knock to a user.
    """
    event_id, triggered_by, channel = body.event_id, body.triggered_by, body.channel
    user = _user_store.get(user_id)
    event = _event_store.get(event_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    cluster = _matcher.match_user(user)
    slider = user.serendipity_slider

    combined, precision, explain = score_knock(event, user, cluster, slider, distance_miles=0.5)

    knock = _deliverer.dispatch(
        user_id=user_id,
        event_id=event_id,
        triggered_by=triggered_by,
        channel=channel,
        precision_score=precision,
        serendipity_score=combined - precision,
        cluster_id=cluster.id if cluster else "",
        explain_text=explain,
    )

    # Set cooldown so user doesn't get the same knock again
    _location_engine.set_cooldown(user_id, event_id)

    # Increment event knock count
    _event_store.increment_knock(event_id)

    return {
        "knock_id": knock.id,
        "event_id": event_id,
        "explain": explain,
        "score": round(combined, 3),
    }


@router.post("/feedback")
async def submit_feedback(body: FeedbackRequest, user_id: str = Depends(require_user)):
    """
    Record user feedback on a knock.
    signal: dismissed | saved | navigated | went_liked | went_disliked | not_interested
    """
    knock_id, signal = body.knock_id, body.signal

    # Ownership is checked before recording, so one user cannot poison another
    # user's feedback history (which trains the cluster model).
    knock = _deliverer.get_knock(knock_id)
    if not knock:
        raise HTTPException(status_code=404, detail="Knock not found")
    if knock.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not your knock")

    success, value = ingest_feedback(knock_id, signal, _deliverer)
    if not success:
        raise HTTPException(status_code=400, detail="Invalid feedback signal")

    # Feed into trainer for cluster model update. The event's category has to
    # come along or the trainer's category-learning branches never fire — it
    # was previously called with the default empty string.
    from knock_knock.core.model import FeedbackSignal
    event = _event_store.get(knock.event_id)
    _trainer.process_feedback(
        knock.user_id, knock_id, FeedbackSignal(signal),
        event_category=event.category if event else "",
    )

    return {
        "knock_id": knock_id,
        "signal": signal,
        "value": value,
    }


@router.get("/history/{user_id}")
async def knock_history(
    user_id: str, limit: int = 20, caller_id: str = Depends(require_user)
):
    if user_id != caller_id:
        raise HTTPException(status_code=403, detail="Not your knock history")
    knocks = _deliverer.knocks_for_user(user_id)
    knocks.sort(key=lambda k: k.created_at, reverse=True)
    return {
        "user_id": user_id,
        "knocks": [k.to_dict() for k in knocks[:limit]],
        "count": min(len(knocks), limit),
    }
