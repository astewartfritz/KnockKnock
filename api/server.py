from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from knock_knock.core.store import UserStore, TractStore, EventStore
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.delivery.push import KnockDeliverer
from knock_knock.trigger.location import LocationEngine, KnockScheduler
from knock_knock.core.rl import FeedbackTrainer
from knock_knock.api.routes import signup, events, knocks
from knock_knock.api.middleware.geo import LocationUpdateMiddleware


def create_app(data_dir: str = "data") -> FastAPI:
    app = FastAPI(
        title="Knock Knock",
        description=(
            "Demographic-consensus recommendation engine. "
            "Knows your area, knows your people, sends the right knock."
        ),
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    db_path = f"{data_dir}/knock_knock.db"

    # ── Stores ──
    user_store = UserStore(db_path=db_path)
    tract_store = TractStore(db_path=db_path)
    event_store = EventStore(db_path=db_path)

    # ── Engine ──
    matcher = ClusterMatcher(user_store, tract_store)
    deliverer = KnockDeliverer()
    location_engine = LocationEngine()
    scheduler = KnockScheduler(location_engine)
    trainer = FeedbackTrainer(user_store, matcher)

    # Try to build clusters from existing data
    try:
        clusters = matcher.build_clusters_from_data()
        print(f"Built {len(clusters)} demographic clusters from {user_store.count()} users")
    except Exception as e:
        print(f"Cluster build deferred: {e}")

    # ── Init routes ──
    signup.init_stores(user_store, tract_store)
    events.init_store(event_store)
    knocks.init(user_store, event_store, matcher, deliverer,
                location_engine, scheduler, trainer)

    # ── Register routers ──
    app.include_router(signup.router)
    app.include_router(events.router)
    app.include_router(knocks.router)

    # ── Location middleware ──
    app.add_middleware(LocationUpdateMiddleware)

    # ── Location endpoint ──
    @app.post("/api/location/update")
    async def update_location(user_id: str, lat: float, lng: float):
        from knock_knock.core.engine.scorer import score_knock
        from knock_knock.core.engine.slider import safe_bet_threshold

        user = user_store.get(user_id)
        if not user:
            return {"error": "User not found"}

        active_events = event_store.list_active(limit=200)
        cluster = matcher.match_user(user)

        nearby = location_engine.get_nearby_events(
            lat, lng, active_events, user,
            max_distance_miles=user.preferences.max_range_miles,
        )

        live_knocks = []
        for event, distance in nearby:
            combined, precision, explain = score_knock(
                event, user, cluster,
                slider=user.serendipity_slider,
                distance_miles=distance,
            )
            threshold = safe_bet_threshold(user.serendipity_slider)
            if combined < threshold:
                continue

            knock = deliverer.dispatch(
                user_id=user_id,
                event_id=event.id,
                triggered_by="geo_fence",
                channel="push",
                precision_score=precision,
                serendipity_score=combined - precision,
                cluster_id=cluster.id if cluster else "",
                explain_text=explain,
            )
            location_engine.set_cooldown(user_id, event.id)
            event_store.increment_knock(event.id)

            live_knocks.append({
                "knock_id": knock.id,
                "event_name": event.name,
                "category": event.category,
                "distance_miles": round(distance, 1),
                "score": round(combined, 3),
                "explain": explain,
            })

        live_knocks.sort(key=lambda x: x["score"], reverse=True)
        return {
            "knocks": live_knocks[:3],
            "evaluated": len(nearby),
            "cluster_id": cluster.id if cluster else None,
        }

    # ── Health ──
    @app.get("/api/health")
    async def health():
        from knock_knock.core.engine.scorer import compute_confidence
        clusters = matcher.all_clusters()
        total_confidence = (
            sum(c.confidence for c in clusters) / len(clusters)
            if clusters else 0.0
        )
        return {
            "status": "ok",
            "users": user_store.count(),
            "tracts": tract_store.tract_count(),
            "events": len(event_store.list_active()),
            "clusters": len(clusters),
            "avg_confidence": round(total_confidence, 3),
        }

    # ── Admin ──
    @app.post("/api/admin/rebuild-clusters")
    async def rebuild_clusters():
        count = len(matcher.build_clusters_from_data())
        return {"clusters_rebuilt": count}

    @app.post("/api/admin/import-census")
    async def import_census(state_fips: str = "06"):  # 06 = California
        from knock_knock.ingest import import_state_tracts
        count = import_state_tracts(tract_store, state_fips)
        return {"tracts_imported": count, "state": state_fips}

    return app
