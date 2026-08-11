from __future__ import annotations

import hashlib
import math
from typing import Optional

from knock_knock.core.model import UserProfile, DemographicCluster
from knock_knock.core.store import UserStore, TractStore, KnockStore

# How strongly accumulated feedback moves a category's weight, and how far it
# is allowed to move. Without a bound, one enthusiastic cluster could drive a
# single category's weight arbitrarily high and crowd out everything else.
CATEGORY_LEARNING_RATE = 0.05
CATEGORY_LEARNING_CLAMP = 0.4


class ClusterMatcher:
    """
    Assigns users to demographic clusters and finds adjacent clusters
    for serendipity recommendations.

    Clusters are a derived view, not stored state: membership comes from the
    user table and learned behaviour from the knock log. Both survive a
    restart because neither is held only in memory — the in-process dict is
    a cache, rebuilt whenever the underlying data changes.
    """

    def __init__(
        self,
        user_store: UserStore,
        tract_store: TractStore,
        knock_store: KnockStore | None = None,
    ):
        self._user_store = user_store
        self._tract_store = tract_store
        self._knock_store = knock_store
        self._clusters: dict[str, DemographicCluster] = {}
        self._dirty = True

    def invalidate(self):
        """Mark the cache stale; the next read rebuilds it."""
        self._dirty = True

    def _ensure_fresh(self):
        if self._dirty:
            self.build_clusters_from_data()

    def register_cluster(self, cluster: DemographicCluster):
        self._clusters[cluster.id] = cluster

    def get_cluster(self, cluster_id: str) -> Optional[DemographicCluster]:
        self._ensure_fresh()
        return self._clusters.get(cluster_id)

    def all_clusters(self) -> list[DemographicCluster]:
        self._ensure_fresh()
        return list(self._clusters.values())

    def match_user(self, user: UserProfile) -> Optional[DemographicCluster]:
        """
        Find the best cluster for a user based on demographic fingerprint.
        """
        self._ensure_fresh()
        best: Optional[DemographicCluster] = None
        best_score = 0.0

        for cluster in self._clusters.values():
            score = self._similarity(user, cluster)
            if score > best_score:
                best_score = score
                best = cluster

        return best

    def adjacent_clusters(self, user: UserProfile, top_n: int = 3) -> list[DemographicCluster]:
        """
        Find the most similar clusters that the user is NOT in.
        Used for serendipity recommendations.
        """
        self._ensure_fresh()
        user_cluster = self.match_user(user)
        scored: list[tuple[float, DemographicCluster]] = []

        age_brackets = [
            "18-24", "25-34", "35-44", "45-54", "55-64", "65+",
        ]

        for cluster in self._clusters.values():
            if user_cluster and cluster.id == user_cluster.id:
                continue

            # Adjacency score: how close is this cluster demographically
            score = 0.0

            # Age adjacency
            if user.age_bracket and cluster.age_bracket:
                if user.age_bracket in age_brackets and cluster.age_bracket in age_brackets:
                    dist = abs(
                        age_brackets.index(user.age_bracket) -
                        age_brackets.index(cluster.age_bracket)
                    )
                    score += max(0, 1.0 - dist * 0.3)

            # Income adjacency
            if user.income_tier > 0 and cluster.income_tier > 0:
                inc_dist = abs(user.income_tier - cluster.income_tier)
                score += max(0, 1.0 - inc_dist * 0.25)

            # Family status match
            if user.family_status and cluster.family_status:
                score += 0.2 if user.family_status == cluster.family_status else 0.05

            # Region match
            if user.census_tract_id and cluster.tract_ids:
                if user.census_tract_id in cluster.tract_ids:
                    score += 0.3

            # Density bonus — more data = more reliable
            density_bonus = min(0.2, cluster.user_count / 500)
            score += density_bonus

            scored.append((score, cluster))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_n]]

    MIN_CLUSTER_MEMBERS = 3

    @staticmethod
    def cluster_id_for(age_bracket: str, income_band: int) -> str:
        """
        A stable, opaque id derived from the grouping key.

        Previously each rebuild minted a fresh uuid4, so the cluster_id
        already written onto every stored knock pointed at nothing after a
        restart — the learning was unreachable even once it was persisted.
        Hashing the key keeps the id stable across rebuilds (so history
        reattaches, including for a cluster that fell below the member
        minimum and later recovered) without spelling out someone's age
        bracket and income band wherever the id surfaces.
        """
        digest = hashlib.sha256(f"{age_bracket}|{income_band}".encode())
        return digest.hexdigest()[:8]

    @staticmethod
    def income_band(income_tier: int) -> int:
        """
        Collapse the 1-5 income tier into 3 bands.

        Clustering on the raw tier crossed with age *and* family status gave
        ~150 possible keys, so at any realistic user count almost no group
        reached the minimum size — clusters were never built, match_user()
        always returned None, and the cluster consensus boost contributed
        nothing to scoring.
        """
        if income_tier <= 2:
            return 1        # under ~$100k
        if income_tier == 3:
            return 2        # ~$100k-$150k
        return 3            # $150k+

    def build_clusters_from_data(self) -> list[DemographicCluster]:
        """
        Auto-build clusters from existing user data.
        Groups users by age bracket + income band (6 x 3 = 18 possible keys).
        """
        users = self._user_store.all_users()
        groups: dict[str, list[UserProfile]] = {}

        for user in users:
            if not user.age_bracket:
                continue    # not enough demographic signal to place them
            key = f"{user.age_bracket}|{self.income_band(user.income_tier)}"
            groups.setdefault(key, []).append(user)

        # What every cluster has learned, read back out of the knock log.
        totals = self._knock_store.cluster_totals() if self._knock_store else {}
        signals = self._knock_store.cluster_category_signal() if self._knock_store else {}

        self._clusters = {}
        clusters = []
        for key, members in groups.items():
            if len(members) < self.MIN_CLUSTER_MEMBERS:
                # Too small to be a trustworthy consensus signal. Its history
                # is not lost — the knocks keep the cluster's stable id, so if
                # the group grows back it returns with its memory intact.
                continue

            age_bracket, band = key.split("|")
            cluster_id = self.cluster_id_for(age_bracket, int(band))
            income_tier = round(sum(m.income_tier for m in members) / len(members))
            # Modal family status among members — descriptive only, since it is
            # deliberately not part of the grouping key.
            family_counts: dict[str, int] = {}
            for m in members:
                if m.family_status:
                    family_counts[m.family_status] = family_counts.get(m.family_status, 0) + 1
            family_status = max(family_counts, key=family_counts.get) if family_counts else ""

            # Aggregate tract IDs
            tract_ids = list(set(
                m.census_tract_id for m in members if m.census_tract_id
            ))

            # Aggregate category preferences
            cat_scores: dict[str, float] = {}
            for m in members:
                for cat in m.preferences.categories:
                    cat_scores[cat] = cat_scores.get(cat, 0) + 1
            total = sum(cat_scores.values())
            preferred_categories = {
                k: v / total for k, v in cat_scores.items()
            }

            # Fold in what this cluster actually learned from feedback. The
            # nudge is bounded so sustained enthusiasm for one category cannot
            # crowd out the rest of the distribution.
            for category, signal in signals.get(cluster_id, {}).items():
                nudge = max(
                    -CATEGORY_LEARNING_CLAMP,
                    min(CATEGORY_LEARNING_CLAMP, CATEGORY_LEARNING_RATE * signal),
                )
                preferred_categories[category] = max(
                    0.0, preferred_categories.get(category, 0.0) + nudge
                )

            # Average behavioral signals
            price_avg = sum(m.preferences.price_tier for m in members) / len(members)
            adventure_avg = sum(m.preferences.adventure_level for m in members) / len(members)
            slider_avg = sum(m.serendipity_slider for m in members) / len(members)

            learned = totals.get(cluster_id, {})
            knock_count = learned.get("knock_count", 0)
            conversion_count = learned.get("conversion_count", 0)

            cluster = DemographicCluster(
                id=cluster_id,
                name=f"{age_bracket} / Tier {income_tier} / {family_status}",
                tract_ids=tract_ids,
                age_bracket=age_bracket,
                income_tier=income_tier,
                family_status=family_status,
                preferred_categories=preferred_categories,
                preferred_price_tier=round(price_avg, 1),
                adventure_level_avg=round(adventure_avg, 1),
                serendipity_tolerance_avg=round(slider_avg, 2),
                user_count=len(members),
                knock_count=knock_count,
                conversion_count=conversion_count,
                conversion_rate=(conversion_count / knock_count) if knock_count else 0.0,
            )
            # Without this every cluster reported confidence 0.0, so the
            # avg_confidence in /api/health was always zero.
            from knock_knock.core.engine.scorer import compute_confidence
            cluster.confidence = round(compute_confidence(cluster), 3)

            self.register_cluster(cluster)
            clusters.append(cluster)

        self._dirty = False
        return clusters

    def _similarity(self, user: UserProfile, cluster: DemographicCluster) -> float:
        score = 0.0

        # Age match
        if user.age_bracket == cluster.age_bracket:
            score += 0.30

        # Income match
        if user.income_tier > 0 and cluster.income_tier > 0:
            if user.income_tier == cluster.income_tier:
                score += 0.25
            elif abs(user.income_tier - cluster.income_tier) <= 1:
                score += 0.10

        # Family status match
        if user.family_status and cluster.family_status:
            if user.family_status == cluster.family_status:
                score += 0.20

        # Tract match
        if user.census_tract_id and user.census_tract_id in cluster.tract_ids:
            score += 0.15

        # Category overlap
        user_cats = set(user.preferences.categories)
        cluster_cats = set(cluster.preferred_categories.keys())
        if user_cats and cluster_cats:
            overlap = len(user_cats & cluster_cats) / max(len(user_cats | cluster_cats), 1)
            score += 0.10 * overlap

        return score
