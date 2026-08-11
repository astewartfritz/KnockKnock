"""
ZIP code to census tract crosswalk.

Importing ACS tracts is only half of enrichment: signup starts from a ZIP
code, and nothing in the tract data says which ZIPs sit inside a tract. Until
this mapping is loaded, `tract_for_zip` returns nothing, every signup skips
enrichment, and the failure is completely silent.

The canonical source is the HUD USPS ZIP-to-tract crosswalk, published
quarterly as a CSV with (at least) `ZIP` and `TRACT` columns. Point
`load_crosswalk` at a downloaded copy, or at any CSV with those columns.
"""

from __future__ import annotations

import csv
import io
import logging
import urllib.request
from pathlib import Path
from typing import Iterable, Optional

from knock_knock.core.store import UserStore, TractStore

logger = logging.getLogger("knock_knock")

# HUD publishes these upper-case; other exports vary, so match case-insensitively.
ZIP_COLUMNS = ("zip", "zip_code", "zipcode")
TRACT_COLUMNS = ("tract", "geoid", "tract_id", "geoid10", "geoid20")


class CrosswalkError(Exception):
    pass


def _pick_column(fieldnames: Iterable[str], candidates: tuple[str, ...]) -> Optional[str]:
    lookup = {name.strip().lower(): name for name in fieldnames if name}
    for candidate in candidates:
        if candidate in lookup:
            return lookup[candidate]
    return None


def parse_crosswalk(text: str) -> list[tuple[str, str]]:
    """
    Extract (zip_code, tract_id) pairs from crosswalk CSV text.

    Tract ids are normalised to the 11-digit GEOID the tract store uses, and
    ZIPs to 5 digits, so a file that has dropped leading zeros still lines up.
    """
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise CrosswalkError("Crosswalk file has no header row")

    zip_col = _pick_column(reader.fieldnames, ZIP_COLUMNS)
    tract_col = _pick_column(reader.fieldnames, TRACT_COLUMNS)
    if not zip_col or not tract_col:
        raise CrosswalkError(
            f"Crosswalk needs a ZIP column ({'/'.join(ZIP_COLUMNS)}) and a tract "
            f"column ({'/'.join(TRACT_COLUMNS)}); found: {reader.fieldnames}"
        )

    pairs: list[tuple[str, str]] = []
    for row in reader:
        raw_zip = (row.get(zip_col) or "").strip()
        raw_tract = (row.get(tract_col) or "").strip()
        if not raw_zip or not raw_tract:
            continue
        pairs.append((raw_zip.zfill(5)[:5], raw_tract.zfill(11)))
    return pairs


def load_crosswalk(
    user_store: UserStore,
    source: str,
    tract_store: TractStore | None = None,
    known_tracts_only: bool = True,
) -> dict:
    """
    Load a ZIP-to-tract crosswalk from a local path or URL.

    By default only pairs whose tract is already imported are stored, so a
    nationwide crosswalk can be applied after a single-state import without
    filling the table with mappings that point at tracts we do not have.
    """
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=60) as response:
            text = response.read().decode("utf-8-sig", errors="replace")
    else:
        path = Path(source)
        if not path.exists():
            raise CrosswalkError(f"Crosswalk file not found: {source}")
        text = path.read_text(encoding="utf-8-sig", errors="replace")

    pairs = parse_crosswalk(text)
    mapped = skipped = 0
    for zip_code, tract_id in pairs:
        if known_tracts_only and tract_store and not tract_store.get_tract(tract_id):
            skipped += 1
            continue
        user_store.record_zip_tract(zip_code, tract_id)
        mapped += 1

    logger.info(
        f"Crosswalk loaded: {mapped} ZIP-tract pairs stored, {skipped} skipped "
        f"(tract not imported)"
    )
    return {
        "pairs_in_file": len(pairs),
        "pairs_mapped": mapped,
        "pairs_skipped": skipped,
        "zips_mapped": user_store.mapped_zip_count(),
    }
