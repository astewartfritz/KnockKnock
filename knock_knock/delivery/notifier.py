from __future__ import annotations

import logging
from dataclasses import dataclass, field

from knock_knock.core.model import Event, Knock
from knock_knock.core.store import PushStore
from knock_knock.delivery import webpush

logger = logging.getLogger("knock_knock")


@dataclass
class NotifyReport:
    sent: int = 0
    failed: int = 0
    pruned: int = 0
    skipped_reason: str = ""

    def to_dict(self) -> dict:
        return {
            "sent": self.sent,
            "failed": self.failed,
            "pruned": self.pruned,
            "skipped_reason": self.skipped_reason,
        }


class PushNotifier:
    """
    Delivers dispatched knocks to a user's registered browsers.

    Kept separate from KnockDeliverer so recording a knock stays a local
    database write: the caller decides when to take on network I/O, and a push
    service being slow or down never blocks or fails the knock itself.
    """

    def __init__(self, push_store: PushStore):
        self._store = push_store

    def available(self) -> bool:
        return webpush.push_available()

    def notify_knock(self, knock: Knock, event: Event) -> NotifyReport:
        payload = webpush.knock_payload(
            knock_id=knock.id,
            event_id=event.id,
            event_name=event.name,
            explain=knock.explain_text,
            category=event.category,
        )
        return self.send_payload(knock.user_id, payload)

    def send_payload(self, user_id: str, payload: dict) -> NotifyReport:
        report = NotifyReport()
        if not webpush.push_available():
            report.skipped_reason = webpush.unavailable_reason()
            return report

        for subscription in self._store.subscriptions_for(user_id):
            endpoint = subscription["endpoint"]
            result = webpush.send_push(subscription, payload)
            if result.ok:
                self._store.record_success(endpoint)
                report.sent += 1
                continue

            report.failed += 1
            if result.gone:
                # The browser dropped this subscription; keeping it would mean
                # retrying a dead endpoint on every future knock.
                self._store.delete_subscription(endpoint)
                report.pruned += 1
                logger.info(f"Pruned expired push subscription for user {user_id}")
            else:
                self._store.record_failure(endpoint)
                logger.warning(f"Push failed for user {user_id}: {result.error[:200]}")

        return report
