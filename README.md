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
pip install -e ".[dev]"   # backend
pytest

cd frontend               # frontend
npm test
```

The backend suite in `tests/` covers the JSON API contract end-to-end: signup
tiers, sign-in links, business-name claims, event lifecycle, the geo-fence
middleware, cluster memory across a restart, and the full
seed → evaluate → send → feedback knock flow.

The frontend suite runs on Vitest and concentrates on the parts where a
mistake is expensive or invisible — which bearer token is attached to which
call, what the client puts in a request body, the signed-in and claimed gates,
and the two bugs whose whole symptom was that nothing appeared to happen (a
slider that saved without re-scoring, and a push subscription that hung rather
than failing).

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
| Auth | HMAC-signed bearer tokens (stdlib, no deps) | — |
| Tests | pytest / Vitest + Testing Library | — |
| Push | Web Push / VAPID via `pywebpush` (optional extra) | 1.14+ |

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
│   │   │             #   public/sw.js — Web Push service worker
│   │   └── shared/   # Shared types, API client, UI components
│   ├── package.json
│   └── turbo.json
├── pyproject.toml
└── README.md
```

An event whose `time_end` has passed stops being knocked on and drops out of
discovery, while a recurring one (`repeat` other than `none`/`once`) keeps
running — that timestamp describes an occurrence, not the end of the series.
Owners still see finished events in their own list, marked as such.

The event-owner dashboard lives at `/portal` in the Next.js app (not a
separate HTMX service) — it reuses the same API client and `GeoFenceDrawer`
component as the rest of the frontend. Visit `/portal` and pick any
owner ID (no account needed) to create events and see their knock stats.

## Frontend Pages

| Route | Page | Description |
|-------|------|-------------|
| `/` | Welcome | Landing with Get Started / See Nearby |
| `/login` | Sign In | Request a sign-in link by email |
| `/auth/verify` | Verify | Redeems the link and signs you in |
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

## Authentication

### Signing in

There are no passwords. `POST /api/auth/request-link` emails a single-use link
that expires in 15 minutes; opening it signs you in on that device and marks
the address verified. That is what makes an account recoverable — before it
existed, the token in a browser's local storage was the only handle anyone had
on their account, so clearing site data orphaned it permanently.

A few properties are deliberate:

- The request endpoint answers identically whether or not the address is
  registered, so it can't be used to find out who has an account.
- Links are redeemed by `POST`, not by loading the URL, because mail scanners
  and browser prefetchers follow links — a token spent on that `GET` would be
  gone before the recipient clicked.
- Only a hash of each token is stored, asking for a new link invalidates any
  outstanding one, and requests are rate limited per address and per client.
- The link is never returned in an API response. With no SMTP configured it is
  written to the server log instead, which keeps local development workable.

| Variable | Purpose |
|----------|---------|
| `KNOCK_SMTP_HOST` | SMTP server. Unset means sign-in links are logged, not emailed. |
| `KNOCK_SMTP_PORT` / `KNOCK_SMTP_USER` / `KNOCK_SMTP_PASSWORD` / `KNOCK_SMTP_TLS` | Standard SMTP settings; TLS is on unless set to `false`. |
| `KNOCK_MAIL_FROM` | From address on outbound mail. |
| `KNOCK_APP_URL` | Base URL that sign-in links point at (default `http://localhost:3000`). |

### Business names

A business name belongs to the account that claims it. Claiming requires a
signed-in account with a **verified** email — proving you can read an inbox is
what makes the name yours — and a name already held by someone else is refused.
Before this, claiming minted a token for any string anyone typed, so names were
squatter-takes-all.

An owner token carries the nonce of the claim it was issued under, so releasing
or reassigning a name invalidates outstanding tokens immediately rather than
leaving access alive until they expire. `POST /api/admin/owners/release` and
`/reassign` are the escape hatch for a name taken in error or in dispute —
there is no way to prove ownership of a name retroactively, so somebody has to
be able to undo a claim.

### Tokens

Signup, sign-in and owner-claim return a signed bearer token. Send it as
`Authorization: Bearer <token>` on authenticated routes. The caller's identity
always comes from the token — never from a `user_id` in the request body — so
one account cannot read or act on another's data.

There are two token kinds, and they are not interchangeable: **user** tokens
(from `/api/signup/tier{1,2,3}`) and **owner** tokens (from
`/api/events/claim`). Tokens expire after 30 days.

| Variable | Purpose |
|----------|---------|
| `KNOCK_SECRET` | HMAC signing secret. If unset, an ephemeral per-process secret is generated and every token is invalidated on restart. **Set this in production.** |
| `KNOCK_ADMIN_SECRET` | When set, `/api/admin/*` requires a matching `X-Admin-Secret` header. When unset the admin routes stay open (so the quick-start below works) and the server logs a warning at startup. |
| `KNOCK_VAPID_PUBLIC_KEY` / `KNOCK_VAPID_PRIVATE_KEY` | VAPID keypair for Web Push. Generate with `python -m knock_knock.delivery.webpush`. |
| `KNOCK_VAPID_SUBJECT` | Contact URI the push service can reach on abuse, e.g. `mailto:you@example.com`. |

## Push Notifications

Knocks can arrive as real OS notifications while the app is closed.

```bash
pip install -e ".[push]"
python -m knock_knock.delivery.webpush     # prints the env vars to export
```

Then open **Profile → Notifications** and turn on "Push knocks to this device".
Without the extra installed or the keys set, push reports itself unavailable
and everything else keeps working unchanged — the feed simply stays poll-based.

**A push needs something to trigger it.** Knock evaluation normally runs when
the client posts its location, which stops the moment the app closes — exactly
when a notification is the only way to reach someone. So the server remembers
each user's last known position and `POST /api/admin/sweep` re-evaluates
everyone seen recently who has a push subscription. Point a scheduler at it:

```bash
*/15 * * * * curl -fsS -X POST http://127.0.0.1:8000/api/admin/sweep \
  -H "X-Admin-Secret: $KNOCK_ADMIN_SECRET"
```

The same cooldown, quiet-hours and scoring rules apply as on the live path, so
a sweep cannot spam someone who was just knocked. Subscriptions that a browser
has dropped come back as 404/410 and are pruned automatically.

### Auth (`/api/auth`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/request-link` | — | Email a single-use sign-in link |
| POST | `/verify` | — | Redeem a link, returning a session token |
| GET | `/me` | U | Who the current session belongs to |
| GET | `/status` | — | Whether sign-in emails will actually be delivered |

### Push (`/api/push`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/public-key` | — | VAPID public key + whether push is configured |
| GET | `/status` | U | Whether push is available and how many devices are registered |
| POST | `/subscribe` | U | Register a browser PushSubscription |
| POST | `/unsubscribe` | U | Drop one endpoint, or all of yours when omitted |
| POST | `/test` | U | Send a test notification to your own devices |

## API Routes

Auth column: — public · **U** user token · **O** owner token · **A** admin secret.

### Signup (`/api/signup`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/tier1` | — | Email + ZIP → census-enriched profile, returns token |
| POST | `/tier2` | — | Full preference quiz, returns token |
| POST | `/tier3` | — | Hybrid census + quiz override, returns token |
| GET | `/profile/{user_id}` | U | Get your own profile |
| PATCH | `/profile/{user_id}/slider` | U | Update serendipity slider |
| PATCH | `/profile/{user_id}/preferences` | U | Update preference fields |

### Events (`/api/events`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/claim` | U | Claim a business name (verified account) → owner token |
| GET | `/owned` | U | Business names this account holds |
| POST | `/create` | O | Create event with geo-fence polygon |
| GET | `/list` | — | Public discovery listing of active events |
| GET | `/mine` | O | Your own events, incl. inactive, with conversion stats |
| GET | `/{event_id}` | — | Get event detail |
| POST | `/{event_id}/deactivate` | O | Deactivate one of your events |

### Knocks (`/api/knocks`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/evaluate` | U | Score nearby events (manual refresh — ignores quiet hours) |
| POST | `/send` | U | Dispatch a knock |
| POST | `/feedback` | U | Record feedback on your own knock |
| GET | `/history/{user_id}` | U | Your knock history |

### Location
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/location/update` | U | Proactive geo-fence evaluation → scored knocks. Honours active hours/days; rate-limited per caller. |

### Admin
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/health` | — | Server status, counts, cluster confidence |
| POST | `/api/admin/rebuild-clusters` | A | Rebuild demographic clusters |
| POST | `/api/admin/import-census` | A | Import live ACS tracts (default: California); pass `crosswalk` to map ZIPs too |
| POST | `/api/admin/import-crosswalk` | A | Load a ZIP-to-tract crosswalk from a path or URL |
| POST | `/api/admin/seed` | A | Seed demo users + events `{"user_count":5,"event_count":8}` |
| GET | `/api/admin/clusters` | A | Inspect each cluster and what it has learned |
| GET | `/api/admin/owners` | A | List every claimed business name |
| POST | `/api/admin/owners/release` | A | Free a business name, revoking its tokens |
| POST | `/api/admin/owners/reassign` | A | Move a business name to another account |
| POST | `/api/admin/sweep` | A | Evaluate recently-seen subscribed users and push their knocks |

## How the Consensus Engine Works

1. **Census tracts** — a small ACS sample ships in `knock_knock/ingest/census_sample.json`
   and loads automatically on first boot, so ZIP → tract enrichment works offline.
   `POST /api/admin/import-census` replaces it with live Census Bureau data.

   Importing tracts is only half of it: signup starts from a ZIP, and nothing
   in the tract data says which ZIPs a tract covers. Supply a ZIP-to-tract
   crosswalk — the HUD USPS file, or any CSV with `ZIP` and `TRACT` columns —
   or enrichment stays inert for every ZIP outside the bundled sample:

   ```bash
   curl -X POST "http://127.0.0.1:8000/api/admin/import-crosswalk?source=/path/to/ZIP_TRACT.csv"
   ```

   `GET /api/health` reports `mapped_zips`, so that gap is visible rather than
   silent.
2. **Clusters** — users are grouped by age bracket × income band (3 bands, so 18
   possible groups). A group needs at least 3 members before it is treated as a
   trustworthy consensus signal.
3. **Scoring** — an event's precision score blends category/price/time/distance
   fit, then gets a boost from how much the user's cluster likes that category.
   The serendipity slider dials between that precision score and novelty.
4. **Feedback** — saves, dismissals, and attendance train both the user's own
   preferences and their cluster's category weights.

### Clusters are derived, not stored

A cluster is a view over two tables that are already on disk — membership from
`users`, learned behaviour from `knocks` — so there is no separate cluster
state to fall out of sync or be lost. Every knock records the cluster it was
scored for along with the feedback it received, which makes the knock log the
durable record of what each cluster knows.

Each cluster's id is a hash of its grouping key (age bracket + income band),
so it stays stable across rebuilds: history reattaches to the right cluster,
and a group that drops below the three-member minimum goes dormant rather than
losing what it learned — if it grows back, it returns with its memory. The
in-process dict is only a cache, marked stale when someone signs up, edits
their preferences, or rates a knock, and recomputed on the next read. That
also means a new signup is placed in a cluster immediately instead of waiting
for a restart.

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
