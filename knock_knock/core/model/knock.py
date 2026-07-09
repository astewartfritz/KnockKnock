from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class DeliveryChannel(Enum):
    PUSH = "push"
    SMS = "sms"
    EMAIL = "email"
    IN_APP = "in_app"


class FeedbackSignal(Enum):
    DISMISSED = "dismissed"               # swiped away, no action
    SAVED = "saved"                       # saved for later
    NAVIGATED = "navigated"               # opened maps/directions
    WENT_LIKED = "went_liked"             # attended and enjoyed
    WENT_DISLIKED = "went_disliked"       # attended and did not enjoy
    NOT_INTERESTED = "not_interested"     # explicit "not for me"


@dataclass
class Knock:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    user_id: str = ""
    event_id: str = ""
    triggered_by: str = ""          # "geo_fence" | "batch" | "time" | "serendipity"
    channel: str = "push"           # DeliveryChannel value

    # Scoring
    precision_score: float = 0.0
    serendipity_score: float = 0.0
    cluster_id: str = ""
    explain_text: str = ""          # "People like you in your area like this"

    # Delivery state
    delivered_at: Optional[str] = None
    seen_at: Optional[str] = None

    # Feedback
    feedback: Optional[str] = None  # FeedbackSignal value
    feedback_at: Optional[str] = None
    feedback_value: float = 0.0     # numeric: -1.0 to +1.0

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "event_id": self.event_id,
            "triggered_by": self.triggered_by,
            "channel": self.channel,
            "precision_score": self.precision_score,
            "serendipity_score": self.serendipity_score,
            "cluster_id": self.cluster_id,
            "explain_text": self.explain_text,
            "delivered_at": self.delivered_at,
            "seen_at": self.seen_at,
            "feedback": self.feedback,
            "feedback_at": self.feedback_at,
            "feedback_value": self.feedback_value,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Knock:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
