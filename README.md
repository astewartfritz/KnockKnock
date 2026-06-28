# Knock Knock

**Demographic-consensus recommendation engine.** Knows your area, knows your people, sends the right knock.

A proactive recommendation system that uses **your data, not a broker's**. Combines free public census data with volunteered user preferences to send personalized, location-triggered "knocks" about what to do nearby.

## Philosophy

- **You control the data pipeline.** No third-party data broker. Census data is free and public. User data is volunteered. Feedback is mined from behavior.
- **Proactive, not reactive.** The knock finds you when you're near something relevant — you don't search.
- **Demographically anchored.** Not "what's popular" but "what's popular *with people like you*."
- **Safe to surprise slider.** Dial between high-precision recommendations and serendipitous discoveries.

## Architecture

```
knock_knock/
├── api/           # FastAPI server + routes
├── core/          # Models, stores, engine, RL
├── ingest/        # Census Bureau data pipeline
├── trigger/       # Geo-fence evaluation + scheduler
└── delivery/      # Push notification + knock cards
```

### Data Sources (all under your control)

| Source | What | Cost |
|--------|------|------|
| Census Bureau (ACS) | Income, age, family size, education by tract | Free |
| User signup (Tier 1) | Email + ZIP | Free |
| User signup (Tier 2) | 7-question preference quiz | Free |
| User signup (Tier 3) | Hybrid: census + quiz | Free |
| Feedback loop | Actions, ratings, dismissals | Free |
| Event/place data | Geo-fenced POI, times, prices | Free |

## Signup Tiers

- **Tier 1:** Email + ZIP → auto-enriched with census tract data
- **Tier 2:** Full preference quiz — you own the data entirely
- **Tier 3:** Census enrichment + quiz overrides (your answers win)

## Quick Start

```bash
# Install dependencies
pip install fastapi uvicorn httpx

# Run the server
python -c "import uvicorn; from knock_knock.api.server import create_app; uvicorn.run(create_app(), host='127.0.0.1', port=8000)"
```

## API Routes

### Signup
- `POST /api/signup/tier1` — email + ZIP, census-enriched
- `POST /api/signup/tier2` — full preference quiz
- `POST /api/signup/tier3` — hybrid (census + quiz)

### Events
- `POST /api/events/create` — create event with geo-fence polygon
- `GET /api/events/list` — list active events

### Knocks
- `POST /api/knocks/evaluate` — score nearby events for a user
- `POST /api/knocks/send` — dispatch a knock
- `POST /api/knocks/feedback` — record feedback (went_liked / dismissed / etc.)

### Location
- `POST /api/location/update` — trigger geo-fence evaluation

### Admin
- `POST /api/admin/rebuild-clusters` — rebuild demographic clusters
- `POST /api/admin/import-census` — import census tracts by state

## License

MIT
