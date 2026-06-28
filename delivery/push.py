from __future__ import annotations

from knock_knock.core.model import Knock, FeedbackSignal, UserProfile, Event


class KnockDeliverer:
    """
    Sends knocks to users and records delivery state.
    """

    def __init__(self):
        self._knocks: dict[str, Knock] = {}

    def dispatch(
        self,
        user_id: str,
        event_id: str,
        triggered_by: str,
        channel: str,
        precision_score: float,
        serendipity_score: float,
        cluster_id: str,
        explain_text: str,
    ) -> Knock:
        """Create and dispatch a knock."""
        knock = Knock(
            user_id=user_id,
            event_id=event_id,
            triggered_by=triggered_by,
            channel=channel,
            precision_score=precision_score,
            serendipity_score=serendipity_score,
            cluster_id=cluster_id,
            explain_text=explain_text,
        )
        self._knocks[knock.id] = knock
        return knock

    def record_seen(self, knock_id: str) -> bool:
        knock = self._knocks.get(knock_id)
        if not knock:
            return False
        from datetime import datetime, timezone
        knock.seen_at = datetime.now(timezone.utc).isoformat()
        return True

    def record_feedback(
        self,
        knock_id: str,
        signal: FeedbackSignal,
    ) -> tuple[bool, float]:
        """
        Record user feedback on a knock.

        Returns:
            (success, feedback_value)
        """
        knock = self._knocks.get(knock_id)
        if not knock:
            return (False, 0.0)

        from datetime import datetime, timezone
        knock.feedback = signal.value
        knock.feedback_at = datetime.now(timezone.utc).isoformat()
        knock.feedback_value = _signal_value(signal)
        return (True, knock.feedback_value)

    def get_knock(self, knock_id: str) -> Knock | None:
        return self._knocks.get(knock_id)

    def knocks_for_user(self, user_id: str) -> list[Knock]:
        return [k for k in self._knocks.values() if k.user_id == user_id]

    def pending_knocks(self) -> list[Knock]:
        return [k for k in self._knocks.values() if k.delivered_at is None]


def _signal_value(signal: FeedbackSignal) -> float:
    mapping = {
        FeedbackSignal.DISMISSED: -0.2,
        FeedbackSignal.SAVED: 0.3,
        FeedbackSignal.NAVIGATED: 0.6,
        FeedbackSignal.WENT_LIKED: 1.0,
        FeedbackSignal.WENT_DISLIKED: -0.5,
        FeedbackSignal.NOT_INTERESTED: -0.5,
    }
    return mapping.get(signal, 0.0)
