import logging
import os
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from knock_knock.api.auth import admin_is_open, require_admin, require_user

from knock_knock.core.store import (
    UserStore, TractStore, EventStore, KnockStore, PushStore, LoginTokenStore,
    OwnerStore,
)
from knock_knock.core.engine.matcher import ClusterMatcher
from knock_knock.delivery.push import KnockDeliverer
from knock_knock.delivery import PushNotifier, webpush, mailer
from knock_knock.trigger.location import LocationEngine, KnockScheduler
from knock_knock.core.rl import FeedbackTrainer
from knock_knock.api.routes import signup, events, knocks, push, auth as auth_routes
from knock_knock.api.middleware.geo import LocationUpdateMiddleware

logger = logging.getLogger("knock_knock")

class LocationUpdateRequest(BaseModel):
    # The caller is identified by their bearer token, not by the body.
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
    knock_store = KnockStore(db_path=db_path)
    push_store = PushStore(db_path=db_path)
    login_store = LoginTokenStore(db_path=db_path)
    owner_store = OwnerStore(db_path=db_path)

    matcher = ClusterMatcher(user_store, tract_store, knock_store)
    deliverer = KnockDeliverer(knock_store)
    location_engine = LocationEngine(knock_store)
    scheduler = KnockScheduler(location_engine)
    trainer = FeedbackTrainer(user_store, matcher)
    notifier = PushNotifier(push_store)

    logger.info("Knock Knock v0.2.0 starting")
    logger.info(f"Data dir: {os.path.abspath(data_dir)}")
    logger.info(f"Database: {os.path.abspath(db_path)}")
    logger.info(f"CORS origins: {origins}")
    if not webpush.push_available():
        logger.info(f"Web Push disabled: {webpush.unavailable_reason()}")
    if not mailer.smtp_configured():
        logger.warning(mailer.unavailable_reason())
    if admin_is_open():
        logger.warning(
            "KNOCK_ADMIN_SECRET is not set — /api/admin/* endpoints are UNAUTHENTICATED. "
            "Set it before exposing this server beyond localhost."
        )

    if tract_store.tract_count() == 0:
        try:
            from knock_knock.ingest import load_bundled_tracts
            load_bundled_tracts(tract_store, user_store)
        except Exception as e:
            logger.warning(f"Bundled census load failed: {e}")

    try:
        clusters = matcher.build_clusters_from_data()
        logger.info(f"Built {len(clusters)} demographic clusters from {user_store.count()} users")
    except Exception as e:
        logger.warning(f"Cluster build deferred: {e}")

    signup.init_stores(user_store, tract_store, matcher)
    events.init_store(event_store, owner_store, user_store)
    knocks.init(user_store, event_store, matcher, deliverer, location_engine, scheduler, trainer)
    push.init(push_store, notifier)
    auth_routes.init(user_store, login_store)

    app.include_router(signup.router)
    app.include_router(events.router)
    app.include_router(knocks.router)
    app.include_router(push.router)
    app.include_router(auth_routes.router)
    app.add_middleware(LocationUpdateMiddleware)

    def _evaluate_and_dispatch(user, lat: float, lng: float, notify: bool) -> dict:
        """
        Score nearby events for a user, dispatch the ones worth knocking on,
        and optionally push them.

        Shared by the live location update and the background sweep so both
        paths apply identical scheduling, scoring and cooldown rules.
        """
        from knock_knock.core.engine.scorer import score_knock
        from knock_knock.core.engine.slider import safe_bet_threshold

        user_id = user.id
        active_events = event_store.list_active(limit=200)
        cluster = matcher.match_user(user)

        nearby = location_engine.get_nearby_events(
            lat, lng, active_events, user,
            max_distance_miles=user.preferences.max_range_miles,
        )

        live_knocks = []
        suppressed = 0
        pushed = 0
        for event, distance in nearby:
            # This is the proactive path — an unprompted knock — so it honours
            # the user's quiet hours and active days. A manual refresh via
            # /api/knocks/evaluate deliberately skips this gate: the user asked.
            if not scheduler.should_knock_now(user, event, distance):
                suppressed += 1
                continue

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

            if notify:
                # Push is best-effort: a knock is already recorded, so a push
                # service being down must not fail the request.
                report = notifier.notify_knock(knock, event)
                pushed += report.sent

            live_knocks.append({
                "knock_id": knock.id,
                # Without event_id a client that receives a knock has no way to
                # link through to the event it refers to.
                "event_id": event.id,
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
            "suppressed_by_schedule": suppressed,
            "pushed": pushed,
            "cluster_id": cluster.id if cluster else None,
        }

    @app.post("/api/location/update")
    async def update_location(
        body: LocationUpdateRequest, user_id: str = Depends(require_user)
    ):
        user = user_store.get(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Remembered so the sweep can still reach this user once the app is
        # closed and no more location updates are arriving.
        push_store.record_location(user_id, body.lat, body.lng)
        return _evaluate_and_dispatch(user, body.lat, body.lng, notify=True)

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
            # Zero here means every signup silently skips census enrichment,
            # however many tracts have been imported.
            "mapped_zips": user_store.mapped_zip_count(),
            "events": len(event_store.list_active()),
            "clusters": len(clusters),
            "avg_confidence": round(total_confidence, 3),
        }

    @app.get("/api/admin/clusters", dependencies=[Depends(require_admin)])
    async def list_clusters():
        """
        Inspect what each cluster currently is and what it has learned.

        Cluster state is derived from the user table and the knock log, so
        this is a read of that computation rather than of stored counters.
        """
        clusters = matcher.all_clusters()
        return {
            "clusters": [c.to_dict() for c in clusters],
            "count": len(clusters),
        }

    @app.post("/api/admin/rebuild-clusters", dependencies=[Depends(require_admin)])
    async def rebuild_clusters():
        try:
            count = len(matcher.build_clusters_from_data())
            return {"clusters_rebuilt": count}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/admin/import-census", dependencies=[Depends(require_admin)])
    async def import_census(state_fips: str = "06", crosswalk: str = ""):
        """
        Import ACS tracts, and optionally the ZIP-to-tract crosswalk.

        Importing tracts alone leaves enrichment inert, because signup starts
        from a ZIP and nothing in the tract data says which ZIPs it covers.
        The response reports how many ZIPs actually resolve afterwards so that
        gap is visible rather than silent.
        """
        from knock_knock.ingest import import_state_tracts, load_crosswalk, CrosswalkError
        try:
            count = import_state_tracts(tract_store, state_fips)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

        result = {
            "tracts_imported": count,
            "state": state_fips,
            "mapped_zips": user_store.mapped_zip_count(),
        }

        if crosswalk:
            try:
                result["crosswalk"] = load_crosswalk(user_store, crosswalk, tract_store)
                result["mapped_zips"] = result["crosswalk"]["zips_mapped"]
            except CrosswalkError as e:
                raise HTTPException(status_code=400, detail=str(e))
            except Exception as e:
                raise HTTPException(status_code=502, detail=f"Crosswalk load failed: {e}")

        if not result["mapped_zips"]:
            result["warning"] = (
                "No ZIP maps to a tract, so signups will not be enriched. Supply a "
                "HUD USPS ZIP-to-tract crosswalk via the 'crosswalk' parameter."
            )
        return result

    @app.post("/api/admin/import-crosswalk", dependencies=[Depends(require_admin)])
    async def import_crosswalk(source: str):
        """Load a ZIP-to-tract crosswalk from a local path or URL."""
        from knock_knock.ingest import load_crosswalk, CrosswalkError
        try:
            return load_crosswalk(user_store, source, tract_store)
        except CrosswalkError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Crosswalk load failed: {e}")

    @app.get("/api/admin/owners", dependencies=[Depends(require_admin)])
    async def list_owner_claims():
        rows = owner_store._conn.execute(
            "SELECT * FROM event_owners ORDER BY created_at"
        ).fetchall()
        return {"owners": [dict(r) for r in rows], "count": owner_store.count()}

    @app.post("/api/admin/owners/release", dependencies=[Depends(require_admin)])
    async def release_owner(owner_id: str):
        """
        Free a business name.

        The escape hatch for a name claimed in error or in dispute — there is
        no way to prove ownership of a name retroactively, so someone has to be
        able to undo a claim. Any token already issued for it stops working.
        """
        released = owner_store.release(owner_id)
        if not released:
            raise HTTPException(status_code=404, detail="That name is not claimed")
        return {"owner_id": owner_id, "released": True}

    @app.post("/api/admin/owners/reassign", dependencies=[Depends(require_admin)])
    async def reassign_owner(owner_id: str, user_id: str):
        """Hand a business name to a different account."""
        if not user_store.get(user_id):
            raise HTTPException(status_code=404, detail="No such account")
        return owner_store.reassign(owner_id, user_id).to_dict()

    @app.post("/api/admin/sweep", dependencies=[Depends(require_admin)])
    async def sweep(within_hours: int = 24):
        """
        Evaluate every recently-seen, push-subscribed user and knock on the
        ones near something worth surfacing.

        This is what makes push genuinely proactive. Knock evaluation is
        otherwise driven entirely by the client posting its location, which
        stops the moment the app is closed — exactly when a push notification
        is the only way to reach someone. Point a scheduler at this endpoint.
        """
        locations = push_store.recent_locations(within_seconds=within_hours * 3600)
        subscribed = set(push_store.subscribed_user_ids())

        swept = knocked = pushed = 0
        for user_id in subscribed & locations.keys():
            user = user_store.get(user_id)
            if not user:
                continue
            lat, lng = locations[user_id]
            result = _evaluate_and_dispatch(user, lat, lng, notify=True)
            swept += 1
            knocked += len(result["knocks"])
            pushed += result["pushed"]

        return {
            "users_swept": swept,
            "candidates": len(subscribed & locations.keys()),
            "knocks_dispatched": knocked,
            "pushes_sent": pushed,
            "push_available": webpush.push_available(),
        }

    @app.post("/api/admin/seed", dependencies=[Depends(require_admin)])
    async def seed_data(body: SeedRequest):
        import random
        from knock_knock.core.model import (
            UserProfile, UserPreferences, SignupTier, Event, GeoFence, DemographicTag,
        )

        CATEGORIES = ["food", "outdoors", "arts", "music", "sports", "shopping", "nightlife", "family", "education", "wellness"]

        # Draw seeded users from a handful of correlated archetypes rather than
        # sampling every attribute independently. Uniform random draws spread
        # users across ~150 demographic combinations, so no group ever reached
        # the cluster minimum and the consensus engine had nothing to work with.
        # Real populations cluster; this seeds data that does too.
        ARCHETYPES = [
            {
                "age_bracket": "25-34", "income_tier": 4, "family_status": "single",
                "categories": ["nightlife", "music", "food", "arts"],
                "price_tier": 3, "adventure_level": 4, "max_range_miles": 15, "has_kids": False,
            },
            {
                "age_bracket": "25-34", "income_tier": 2, "family_status": "couple",
                "categories": ["food", "outdoors", "music"],
                "price_tier": 2, "adventure_level": 4, "max_range_miles": 12, "has_kids": False,
            },
            {
                "age_bracket": "35-44", "income_tier": 4, "family_status": "young_kids",
                "categories": ["family", "outdoors", "education", "food"],
                "price_tier": 3, "adventure_level": 2, "max_range_miles": 8, "has_kids": True,
            },
            {
                "age_bracket": "45-54", "income_tier": 5, "family_status": "teens",
                "categories": ["arts", "food", "wellness", "shopping"],
                "price_tier": 4, "adventure_level": 3, "max_range_miles": 20, "has_kids": True,
            },
            {
                "age_bracket": "55-64", "income_tier": 3, "family_status": "empty_nest",
                "categories": ["arts", "wellness", "education", "outdoors"],
                "price_tier": 2, "adventure_level": 2, "max_range_miles": 10, "has_kids": False,
            },
        ]
        ZIPS = ["90210", "10001", "60614", "94102", "98101"]

        created_users = 0
        for i in range(body.user_count):
            arch = ARCHETYPES[i % len(ARCHETYPES)]
            zip_code = random.choice(ZIPS)
            tracts = user_store.tract_for_zip(zip_code)

            # Jitter around the archetype so members are similar, not identical.
            extra = [c for c in CATEGORIES if c not in arch["categories"]]
            categories = arch["categories"] + random.sample(extra, random.randint(0, 2))

            prefs = UserPreferences(
                categories=categories,
                price_tier=max(1, min(4, arch["price_tier"] + random.randint(-1, 1))),
                adventure_level=max(1, min(5, arch["adventure_level"] + random.randint(-1, 1))),
                max_range_miles=max(3, arch["max_range_miles"] + random.randint(-3, 3)),
                has_kids=arch["has_kids"],
            )
            profile = UserProfile(
                id=f"seed_user_{i}",
                email=f"seed{i}@knock.test",
                zip_code=zip_code,
                census_tract_id=tracts[0] if tracts else "",
                signup_tier=SignupTier.TIER_2,
                age_bracket=arch["age_bracket"],
                income_tier=max(1, min(5, arch["income_tier"] + random.randint(-1, 1))),
                family_status=arch["family_status"],
                preferences=prefs,
                serendipity_slider=round(random.uniform(0.15, 0.6), 2),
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
