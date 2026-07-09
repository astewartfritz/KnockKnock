import logging
import os
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from knock_knock.core.store import UserStore, TractStore, EventStore
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.delivery.push import KnockDeliverer
from knock_knock.trigger.location import LocationEngine, KnockScheduler
from knock_knock.core.rl import FeedbackTrainer
from knock_knock.api.routes import signup, events, knocks
from knock_knock.api.middleware.geo import LocationUpdateMiddleware

logger = logging.getLogger("knock_knock")

class LocationUpdateRequest(BaseModel):
    user_id: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)

class SeedRequest(BaseModel):
    user_count: int = Field(default=5, ge=1, le=50)
    event_count: int = Field(default=8, ge=1, le=50)

def create_app(data_dir: str = "data") -> FastAPI:
    app = FastAPI(
        title="Knock Knock",
        description="Demographic-consensus recommendation engine. Knows your area, knows your people, sends the right knock.",
        version="0.2.0",
    )

    origins = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    os.makedirs(data_dir, exist_ok=True)
    db_path = os.path.join(data_dir, "knock_knock.db")

    user_store = UserStore(db_path=db_path)
    tract_store = TractStore(db_path=db_path)
    event_store = EventStore(db_path=db_path)

    matcher = ClusterMatcher(user_store, tract_store)
    deliverer = KnockDeliverer()
    location_engine = LocationEngine()
    scheduler = KnockScheduler(location_engine)
    trainer = FeedbackTrainer(user_store, matcher)

    logger.info("Knock Knock v0.2.0 starting")
    logger.info(f"Data dir: {os.path.abspath(data_dir)}")
    logger.info(f"Database: {os.path.abspath(db_path)}")
    logger.info(f"CORS origins: {origins}")

    try:
        clusters = matcher.build_clusters_from_data()
        logger.info(f"Built {len(clusters)} demographic clusters from {user_store.count()} users")
    except Exception as e:
        logger.warning(f"Cluster build deferred: {e}")

    signup.init_stores(user_store, tract_store)
    events.init_store(event_store)
    knocks.init(user_store, event_store, matcher, deliverer, location_engine, scheduler, trainer)

    app.include_router(signup.router)
    app.include_router(events.router)
    app.include_router(knocks.router)
    app.add_middleware(LocationUpdateMiddleware)

    @app.post("/api/location/update")
    async def update_location(body: LocationUpdateRequest):
        from knock_knock.core.engine.scorer import score_knock
        from knock_knock.core.engine.slider import safe_bet_threshold

        user = user_store.get(body.user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        active_events = event_store.list_active(limit=200)
        cluster = matcher.match_user(user)

        nearby = location_engine.get_nearby_events(
            body.lat, body.lng, active_events, user,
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
                user_id=body.user_id,
                event_id=event.id,
                triggered_by="geo_fence",
                channel="push",
                precision_score=precision,
                serendipity_score=combined - precision,
                cluster_id=cluster.id if cluster else "",
                explain_text=explain,
            )
            location_engine.set_cooldown(body.user_id, event.id)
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
            "version": "0.2.0",
            "users": user_store.count(),
            "tracts": tract_store.tract_count(),
            "events": len(event_store.list_active()),
            "clusters": len(clusters),
            "avg_confidence": round(total_confidence, 3),
        }

    @app.post("/api/admin/rebuild-clusters")
    async def rebuild_clusters():
        try:
            count = len(matcher.build_clusters_from_data())
            return {"clusters_rebuilt": count}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/admin/import-census")
    async def import_census(state_fips: str = "06"):
        from knock_knock.ingest import import_state_tracts
        try:
            count = import_state_tracts(tract_store, state_fips)
            return {"tracts_imported": count, "state": state_fips}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/admin/seed")
    async def seed_data(body: SeedRequest):
        import random
        from knock_knock.core.model import (
            UserProfile, UserPreferences, SignupTier, Event, GeoFence, DemographicTag,
        )

        CATEGORIES = ["food", "outdoors", "arts", "music", "sports", "shopping", "nightlife", "family", "education", "wellness"]
        AGE_BRACKETS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
        FAMILY_STATUSES = ["single", "couple", "young_kids", "teens", "empty_nest"]

        created_users = 0
        for i in range(body.user_count):
            prefs = UserPreferences(
                categories=random.sample(CATEGORIES, random.randint(3, 6)),
                price_tier=random.randint(1, 4),
                adventure_level=random.randint(1, 5),
                max_range_miles=random.randint(3, 20),
                has_kids=random.choice([True, False]),
            )
            profile = UserProfile(
                id=f"seed_user_{i}",
                email=f"seed{i}@knock.test",
                zip_code=random.choice(["90210", "10001", "60614", "94102", "98101"]),
                signup_tier=SignupTier.TIER_2,
                age_bracket=random.choice(AGE_BRACKETS),
                income_tier=random.randint(1, 5),
                family_status=random.choice(FAMILY_STATUSES),
                preferences=prefs,
                serendipity_slider=round(random.uniform(0.1, 0.9), 2),
            )
            user_store.save(profile)
            created_users += 1

        created_events = 0
        event_names = ["Joe's Pizza", "Sunday Jazz", "Farmers Market", "Hiking Trail", "Art Gallery", "Yoga in Park",
                       "Taco Stand", "Comedy Club", "Wine Tasting", "Book Reading", "Run Club", "Sushi Spot"]
        for name in event_names[:body.event_count]:
            lat = 34.05 + random.uniform(-0.05, 0.05)
            lng = -118.25 + random.uniform(-0.05, 0.05)
            fence = GeoFence(points=[
                (lat - 0.002, lng - 0.002),
                (lat - 0.002, lng + 0.002),
                (lat + 0.002, lng + 0.002),
                (lat + 0.002, lng - 0.002),
            ])
            ev = Event(
                owner_id="seed_owner",
                name=name,
                description=f"A great {name.lower()} experience near you.",
                category=random.choice(CATEGORIES),
                price_tier=random.randint(1, 4),
                location_name=name,
                address=f"{random.randint(100, 9999)} {random.choice(['Main', 'Oak', 'Broadway', 'Market'])} St",
                geo_fence=fence,
                target_demographics=DemographicTag(),
                tags=random.sample(["pizza", "live", "family", "date-night", "outdoor", "indoor", "free", "premium"], 3),
            )
            event_store.save(ev)
            created_events += 1

        try:
            clusters = matcher.build_clusters_from_data()
            cluster_count = len(clusters)
        except Exception:
            cluster_count = 0

        return {
            "users_created": created_users,
            "events_created": created_events,
            "clusters_built": cluster_count,
        }

    return app


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("knock_knock.api.server:app", host="127.0.0.1", port=8000, reload=True)
