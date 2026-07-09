from __future__ import annotations

from knock_knock.core.model import FeedbackSignal
from knock_knock.delivery.push import KnockDeliverer


def ingest_feedback(
    knock_id: str,
    signal: str,
    deliverer: KnockDeliverer,
) -> tuple[bool, float]:
    """
    Ingest raw feedback string from user and route to deliverer.
    """
    signal_map = {
        "dismissed": FeedbackSignal.DISMISSED,
        "saved": FeedbackSignal.SAVED,
        "navigated": FeedbackSignal.NAVIGATED,
        "went_liked": FeedbackSignal.WENT_LIKED,
        "went_disliked": FeedbackSignal.WENT_DISLIKED,
        "not_interested": FeedbackSignal.NOT_INTERESTED,
    }
    fb = signal_map.get(signal)
    if not fb:
        return (False, 0.0)
    return deliverer.record_feedback(knock_id, fb)
