from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from knock_knock.core.model import FeedbackSignal, DemographicCluster
from knock_knock.core.store import UserStore
from knock_knock.core.engine.matcher import ClusterMatcher


class FeedbackTrainer:
    """
    Processes user feedback and retrains cluster consensus models.
    Runs as a batch job (daily) or on-demand per user.
    """

    def __init__(
        self,
        user_store: UserStore,
        cluster_matcher: ClusterMatcher,
    ):
        self._user_store = user_store
        self._matcher = cluster_matcher

    def process_feedback(
        self,
        user_id: str,
        knock_id: str,
        signal: FeedbackSignal,
        event_category: str = "",
    ) -> dict:
        """
        Process a single feedback signal and update relevant cluster(s).

        Returns:
            dict with updates applied
        """
        user = self._user_store.get(user_id)
        if not user:
            return {"error": "User not found"}

        user.feedback_count += 1
        user.updated_at = datetime.now(timezone.utc).isoformat()
        self._user_store.save(user)

        # Update user's preference weights based on feedback
        if signal == FeedbackSignal.WENT_LIKED and event_category:
            if event_category not in user.preferences.categories:
                user.preferences.categories.append(event_category)
                self._user_store.save(user)

        if signal == FeedbackSignal.WENT_DISLIKED and event_category:
            if event_category in user.preferences.categories:
                user.preferences.categories.remove(event_category)
                self._user_store.save(user)

        # Update cluster consensus
        cluster = self._matcher.match_user(user)
        updates = {}
        if cluster:
            # Update category preference scores
            if signal == FeedbackSignal.WENT_LIKED and event_category:
                cluster.preferred_categories[event_category] = \
                    cluster.preferred_categories.get(event_category, 0) + 0.1

            # Counted once per feedback event. WENT_LIKED previously
            # incremented conversion_count twice (and DISMISSED bumped
            # knock_count on top of the unconditional increment below),
            # which inflated conversion_rate above its true value.
            if signal == FeedbackSignal.WENT_LIKED:
                cluster.conversion_count += 1

            cluster.knock_count += 1
            cluster.conversion_rate = cluster.conversion_count / cluster.knock_count

            cluster.last_updated = datetime.now(timezone.utc).isoformat()
            self._matcher.register_cluster(cluster)

            updates = {
                "cluster_id": cluster.id,
                "cluster_conversion_rate": cluster.conversion_rate,
                "user_feedback_count": user.feedback_count,
            }

        return updates

    def batch_retrain_clusters(self) -> list[DemographicCluster]:
        """
        Rebuild all clusters from scratch using current user data.
        Run daily.
        """
        return self._matcher.build_clusters_from_data()

    def retrain_user_cluster(self, user_id: str) -> Optional[DemographicCluster]:
        """
        Reassign a user to their best cluster.
        """
        user = self._user_store.get(user_id)
        if not user:
            return None
        return self._matcher.match_user(user)

    def cluster_stats(self) -> dict:
        """Summary stats for all clusters."""
        clusters = self._matcher.all_clusters()
        return {
            "cluster_count": len(clusters),
            "total_users": sum(c.user_count for c in clusters),
            "avg_conversion": (
                sum(c.conversion_rate for c in clusters) / len(clusters)
                if clusters else 0.0
            ),
            "high_confidence": sum(
                1 for c in clusters if c.confidence > 0.7
            ),
        }
