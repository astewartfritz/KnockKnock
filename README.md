# Knock Knock

**Demographic-consensus recommendation engine.** Knows your area, knows your people, sends the right knock.

A proactive recommendation system that uses **your data, not a broker's**. Combines free public census data with volunteered user preferences to send personalized, location-triggered "knocks" about what to do nearby.

## Quick Start

### Backend

From the repository root (where `pyproject.toml` lives):

```bash
pip install -e .
python -m knock_knock.api.server
```

The API starts at `http://127.0.0.1:8000`. Health check: `GET /api/health`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The UI starts at `http://localhost:3000`.

### Tests

```bash
pip install -e ".[dev]"
pytest
```

The suite in `tests/` covers the JSON API contract end-to-end (signup
tiers, event creation, the geo-fence middleware, and the full
seed → evaluate → send → feedback knock flow).

### Seed Demo Data

```bash
curl -X POST http://127.0.0.1:8000/api/admin/seed \
  -H "Content-Type: application/json" \
  -d '{"user_count": 5, "event_count": 8}'
```

Or visit the frontend at `http://localhost:3000` and sign up.

## Philosophy

- **You control the data pipeline.** No third-party data broker. Census data is free and public. User data is volunteered. Feedback is mined from behavior.
- **Proactive, not reactive.** The knock finds you when you're near something relevant — you don't search.
- **Demographically anchored.** Not "what's popular" but "what's popular *with people like you*."
- **Serendipity slider.** Dial between high-precision recommendations and serendipitous discoveries.

## Signup Tiers

| Tier | Name | Description |
|------|------|-------------|
| 1 | Fast Start | Email + ZIP → auto-enriched with census tract data |
| 2 | Full Control | 4-step preference quiz — you own the data entirely |
| 3 | Best of Both | Census enrichment + your preferences override where they differ |

## Tech Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Backend | Python / FastAPI / Uvicorn | 3.13+ / 0.136+ / 0.42+ |
| Frontend | Next.js / React / TypeScript | 16.2 / 19.2 / 5.9 |
| Styling | Tailwind CSS | 3.4 |
| Maps | Leaflet (client-side, no API key) | 1.9 |
| Data | SQLite / Census Bureau ACS API | — |

## Project Structure

```
knock_knock/
├── api/              # FastAPI server + routes (signup, events, knocks)
│   ├── server.py     # App factory, CORS, health, location, admin, seed
│   ├── routes/       # signup.py, events.py, knocks.py
│   └── middleware/   # Location update middleware
├── core/
│   ├── model/        # User, Event, GeoFence, Preferences dataclasses
│   ├── store/        # SQLite-backed UserStore, EventStore, TractStore
│   ├── engine/       # Scorer, ClusterMatcher, slider, confidence
│   └── rl/           # FeedbackTrainer, batch retrain
├── ingest/           # Census Bureau ACS data pipeline
├── trigger/          # Geo-fence evaluation, KnockScheduler
├── delivery/         # Push notification + knock card dispatch
├── frontend/         # Next.js monorepo (Turborepo)
│   ├── packages/
│   │   ├── app/      # Next.js app (11 pages, incl. /portal for event owners)
│   │   └── shared/   # Shared types, API client, UI components
│   ├── package.json
│   └── turbo.json
├── pyproject.toml
└── README.md
```

The event-owner dashboard lives at `/portal` in the Next.js app (not a
separate HTMX service) — it reuses the same API client and `GeoFenceDrawer`
component as the rest of the frontend. Visit `/portal` and pick any
owner ID (no account needed) to create events and see their knock stats.

## Frontend Pages

| Route | Page | Description |
|-------|------|-------------|
| `/` | Welcome | Landing with Get Started / See Nearby |
| `/signup` | Signup | Tier selector (Fast Start / Full Control / Best of Both) |
| `/signup/tier1` | Tier 1 | Email + ZIP, census enrichment |
| `/signup/tier2` | Tier 2 | 4-step quiz (profile → interests → style → confirm) |
| `/signup/tier3` | Tier 3 | Census preview + user overrides + interests |
| `/feed` | Feed | Knock feed with feed/map toggle, serendipity slider |
| `/map` | Map | Full Leaflet map with colored score markers |
| `/event/[id]` | Event Detail | Hero, match reason, description, map, save/share |
| `/profile` | Profile | Stats, serendipity slider, preferences, delete data |
| `/portal` | Owner Dashboard | List your events, knock/conversion stats, deactivate |
| `/portal/new` | Create Event | Name, category, price, geo-fence drawer, tags |

## API Routes

### Signup (`/api/signup`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/tier1` | Email + ZIP → census-enriched profile |
| POST | `/tier2` | Full preference quiz (7 fields) |
| POST | `/tier3` | Hybrid census + quiz override |
| GET | `/profile/{user_id}` | Get user profile |
| PATCH | `/profile/{user_id}/slider` | Update serendipity slider |
| PATCH | `/profile/{user_id}/preferences` | Update preference fields |

### Events (`/api/events`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/create` | Create event with geo-fence polygon |
| GET | `/list` | List active events (filter by category, owner) |
| GET | `/{event_id}` | Get event detail |
| POST | `/{event_id}/deactivate` | Deactivate an event |

### Knocks (`/api/knocks`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/evaluate` | Score nearby events for a user |
| POST | `/send` | Dispatch a knock |
| POST | `/feedback` | Record feedback (went_liked / dismissed / etc.) |

### Location
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/location/update` | Trigger geo-fence evaluation → returns scored knocks |

### Admin
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Server status, counts, cluster confidence |
| POST | `/api/admin/rebuild-clusters` | Rebuild demographic clusters |
| POST | `/api/admin/import-census` | Import census tracts (default: California) |
| POST | `/api/admin/seed` | Seed demo users + events `{"user_count":5,"event_count":8}` |

## Shared UI Components (`@knock/shared`)

| Component | Props | Description |
|-----------|-------|-------------|
| `KnockCard` | `knock, onSave, onNavigate, onDismiss, compact` | Recommendation card |
| `MapView` | `center, knocks, onKnockTap, height` | Leaflet map with score pins |
| `SerendipitySlider` | `value, onChange, disabled` | Safe↔Surprise slider (0–1) |
| `Badge` | `text, color` | Colored category badge |
| `Button` | `variant, label, onClick, disabled, loading, size` | Action button (primary/secondary/ghost/danger) |
| `GeoFenceDrawer` | `onFenceComplete, initialPoints` | Polygon drawing tool (event owner portal) |
| `LoadingSpinner` | `size, label` | Animated loading indicator |
| `EmptyState` | `icon, title, description, action` | Empty/no-results state |

## Data Flow

1. **User signs up** via Tier 1/2/3 → profile stored in SQLite
2. **Admin creates events** with geo-fence polygons → stored in SQLite
3. **Census data imported** via ACS API → tract store
4. **Cluster matcher** groups users by demographics
5. **User moves** → `POST /api/location/update` triggers geo-fence evaluation
6. **Scoring engine** ranks nearby events by precision + serendipity slider
7. **Top knocks** (max 3) returned as push notifications
8. **Feedback loop** — user actions/ratings train the model

## Port Configuration

The backend defaults to port **8000**. If that's taken (e.g. by another app), set a different port:

```python
# in server.py, or via the CLI:
python -c "import uvicorn; from knock_knock.api.server import create_app; uvicorn.run(create_app(), host='127.0.0.1', port=8002)"
```

The frontend defaults to port **3000** and expects the backend at `http://127.0.0.1:8000`. Override with:

```bash
# frontend/packages/app/.env.local
NEXT_PUBLIC_API_URL=http://127.0.0.1:8002
```

## Requirements

- **Python 3.11+** (tested on 3.13)
- **Node.js 18+** (tested on 22.x)
- **npm 10+**
- No API keys required (maps use OpenStreetMap tiles, census uses free ACS API)

## License

MIT
