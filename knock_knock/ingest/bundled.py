from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from knock_knock.core.store import TractStore, UserStore

logger = logging.getLogger("knock_knock")

SAMPLE_PATH = Path(__file__).parent / "census_sample.json"


def load_bundled_tracts(tract_store: TractStore, user_store: UserStore) -> int:
    """
    Load the in-repo ACS tract sample and its ZIP -> tract mappings.

    Without this the tract store starts empty, so every signup's census
    enrichment silently no-ops and the demographic half of the scoring model
    never contributes. Called on startup when no tracts are present; the live
    Census API import (POST /api/admin/import-census) supersedes it.
    """
    if not SAMPLE_PATH.exists():
        logger.warning(f"Bundled census sample missing at {SAMPLE_PATH}")
        return 0

    payload = json.loads(SAMPLE_PATH.read_text())
    now = datetime.now(timezone.utc).isoformat()
    loaded = 0

    for tract in payload.get("tracts", []):
        zip_code = tract.pop("zip_code", "")
        tract_store.upsert_tract({**tract, "imported_at": now})
        if zip_code:
            user_store.record_zip_tract(zip_code, tract["tract_id"])
        loaded += 1

    logger.info(f"Loaded {loaded} bundled census tracts ({payload.get('source', 'unknown source')})")
    return loaded
