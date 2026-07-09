from __future__ import annotations

import csv
import io
import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from knock_knock.core.store import TractStore


# ── Census API ─────────────────────────────────────────────────────

CENSUS_BASE = "https://api.census.gov/data"
ACS_YEAR = "2023"
ACS_DATASET = "acs/acs5"

# Variables we pull from ACS
ACS_VARS = [
    "NAME",
    "B01001_001E",      # Total population
    "B01001_002E",      # Male
    "B01001_026E",      # Female
    "B01001_003E",      # Male under 5
    "B01001_004E",      # Male 5-9
    "B01001_005E",      # Male 10-14
    "B01001_006E",      # Male 15-17
    "B01001_007E",      # Male 18-19
    "B01001_008E",      # Male 20
    "B01001_009E",      # Male 21
    "B01001_010E",      # Male 22-24
    "B01001_011E",      # Male 25-29
    "B01001_012E",      # Male 30-34
    "B01001_013E",      # Male 35-39
    "B01001_014E",      # Male 40-44
    "B01001_015E",      # Male 45-49
    "B01001_016E",      # Male 50-54
    "B01001_017E",      # Male 55-59
    "B01001_018E",      # Male 60-61
    "B01001_019E",      # Male 62-64
    "B01001_020E",      # Male 65-66
    "B01001_021E",      # Male 67-69
    "B01001_022E",      # Male 70-74
    "B01001_023E",      # Male 75-79
    "B01001_024E",      # Male 80-84
    "B01001_025E",      # Male 85+
    "B19013_001E",      # Median household income
    "B25077_001E",      # Median home value
    "B25003_002E",      # Owner-occupied units
    "B25003_003E",      # Renter-occupied units
    "B15003_022E",      # Bachelor's degree
    "B15003_023E",      # Master's degree
    "B15003_024E",      # Professional degree
    "B15003_025E",      # Doctorate degree
    "B11001_001E",      # Total households
    "B11001_002E",      # Family households
    "B11001_003E",      # Married-couple family
    "B11001_004E",      # Male householder, no spouse
    "B11001_005E",      # Female householder, no spouse
    "B25001_001E",      # Housing units
    "B01002_001E",      # Median age
    "B25002_002E",      # Occupied housing units
    "B25002_003E",      # Vacant housing units
    "B03002_003E",      # White alone
    "B03002_004E",      # Black or African American alone
    "B03002_012E",      # Hispanic or Latino
    "B03002_006E",      # Asian alone
]


def build_census_url(state_fips: str = "*", county_fips: str = "*") -> str:
    """Build Census API URL for tract-level data."""
    vars_str = ",".join(ACS_VARS)
    return (
        f"{CENSUS_BASE}/{ACS_YEAR}/{ACS_DATASET}"
        f"?get={vars_str}"
        f"&for=tract:*"
        f"&in=state:{state_fips}"
        f"{f'&in=county:{county_fips}' if county_fips != '*' else ''}"
    )


def fetch_census_tracts(
    state_fips: str = "*",
    county_fips: str = "*",
    api_key: str = "",
) -> list[dict]:
    """
    Fetch tract-level ACS data from Census Bureau API.

    Returns list of dicts with tract_id, demographics, income, etc.
    """
    url = build_census_url(state_fips, county_fips)
    if api_key:
        url += f"&key={api_key}"

    print(f"Fetching: {url[:120]}...")
    req = urllib.request.Request(url, headers={"User-Agent": "KnockKnock/0.1"})

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        print(f"Census API error: {e.code} {e.reason}")
        return []
    except Exception as e:
        print(f"Census request failed: {e}")
        return []

    rows = json.loads(raw)
    if not rows or len(rows) < 2:
        print("No data returned from Census API")
        return []

    headers = rows[0]
    tracts = []

    for row in rows[1:]:
        data = dict(zip(headers, row))

        tract_id = f"{data.get('state', '')}{data.get('county', '')}{data.get('tract', '')}"

        # Extract age buckets from sex-by-age table
        pop_total = _int(data, "B01001_001E")
        age_18_24 = (
            _int(data, "B01001_007E") + _int(data, "B01001_008E") +
            _int(data, "B01001_009E") + _int(data, "B01001_010E") +
            _int(data, "B01001_006E")  # female equivalent (same codes for female)
        )
        # For female age buckets, codes shift by 24
        age_18_24 += (
            _int(data, "B01001_031E") + _int(data, "B01001_032E") +
            _int(data, "B01001_033E") + _int(data, "B01001_034E")
        )

        age_25_34 = (
            _int(data, "B01001_011E") + _int(data, "B01001_012E") +
            _int(data, "B01001_035E") + _int(data, "B01001_036E")
        )
        age_35_44 = (
            _int(data, "B01001_013E") + _int(data, "B01001_014E") +
            _int(data, "B01001_037E") + _int(data, "B01001_038E")
        )
        age_45_54 = (
            _int(data, "B01001_015E") + _int(data, "B01001_016E") +
            _int(data, "B01001_039E") + _int(data, "B01001_040E")
        )
        age_55_64 = (
            _int(data, "B01001_017E") + _int(data, "B01001_018E") +
            _int(data, "B01001_019E") +
            _int(data, "B01001_041E") + _int(data, "B01001_042E") +
            _int(data, "B01001_043E")
        )
        age_65_plus = (
            _int(data, "B01001_020E") + _int(data, "B01001_021E") +
            _int(data, "B01001_022E") + _int(data, "B01001_023E") +
            _int(data, "B01001_024E") + _int(data, "B01001_025E") +
            _int(data, "B01001_044E") + _int(data, "B01001_045E") +
            _int(data, "B01001_046E") + _int(data, "B01001_047E") +
            _int(data, "B01001_048E") + _int(data, "B01001_049E")
        )

        total_housing = _int(data, "B25001_001E")
        occupied = _int(data, "B25002_002E")
        owner_occupied = _int(data, "B25003_002E")
        households = _int(data, "B11001_001E")
        family_households = _int(data, "B11001_002E")

        # Education
        bachelor = (
            _int(data, "B15003_022E") + _int(data, "B15003_023E") +
            _int(data, "B15003_024E") + _int(data, "B15003_025E")
        )

        # Race
        white = _int(data, "B03002_003E")
        black = _int(data, "B03002_004E")
        hispanic = _int(data, "B03002_012E")
        asian = _int(data, "B03002_006E")

        # Calculate derived fields
        pop_density = _calc_density(pop_total, tract_id)
        family_size_avg = (pop_total / family_households) if family_households > 0 else 0
        edu_bachelor_pct = (bachelor / pop_total * 100) if pop_total > 0 else 0
        home_ownership_pct = (owner_occupied / occupied * 100) if occupied > 0 else 0
        diversity = _calc_diversity_index(white, black, hispanic, asian, pop_total)

        tracts.append({
            "tract_id": tract_id,
            "state": data.get("state", ""),
            "county": data.get("county", ""),
            "median_income": _int(data, "B19013_001E"),
            "median_age": _float(data, "B01002_001E"),
            "population": pop_total,
            "pop_density": pop_density,
            "family_size_avg": round(family_size_avg, 2),
            "edu_bachelor_pct": round(edu_bachelor_pct, 1),
            "home_ownership_pct": round(home_ownership_pct, 1),
            "diversity_index": round(diversity, 3),
            "age_18_24": age_18_24,
            "age_25_34": age_25_34,
            "age_35_44": age_35_44,
            "age_45_54": age_45_54,
            "age_55_64": age_55_64,
            "age_65_plus": age_65_plus,
            "race_white_pct": round(white / pop_total * 100, 1) if pop_total > 0 else 0,
            "race_black_pct": round(black / pop_total * 100, 1) if pop_total > 0 else 0,
            "race_hispanic_pct": round(hispanic / pop_total * 100, 1) if pop_total > 0 else 0,
            "race_asian_pct": round(asian / pop_total * 100, 1) if pop_total > 0 else 0,
            "households": households,
            "geometry": "",
            "imported_at": datetime.now(timezone.utc).isoformat(),
        })

    return tracts


def import_state_tracts(
    store: TractStore,
    state_fips: str = "*",
    county_fips: str = "*",
    api_key: str = "",
) -> int:
    """
    Import all tracts for a state (or the whole US) into the store.
    Returns count of tracts imported.
    """
    tracts = fetch_census_tracts(state_fips, county_fips, api_key)
    if not tracts:
        return 0

    store.bulk_upsert(tracts)
    print(f"Imported {len(tracts)} tracts for state={state_fips} county={county_fips}")
    return len(tracts)


def import_all_states(store: TractStore, api_key: str = "") -> int:
    """
    Import all US states (using parallel requests).
    Returns total tract count.
    """
    # List of state FIPS codes
    state_fips_list = [
        "01", "02", "04", "05", "06", "08", "09", "10", "11", "12",
        "13", "15", "16", "17", "18", "19", "20", "21", "22", "23",
        "24", "25", "26", "27", "28", "29", "30", "31", "32", "33",
        "34", "35", "36", "37", "38", "39", "40", "41", "42", "44",
        "45", "46", "47", "48", "49", "50", "51", "53", "54", "55",
        "56",
    ]

    total = 0
    for fips in state_fips_list:
        count = import_state_tracts(store, fips, api_key=api_key)
        total += count
        time.sleep(0.5)  # rate limit

    return total


# ── Helpers ──

def _int(data: dict, key: str) -> int:
    val = data.get(key, "0")
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def _float(data: dict, key: str) -> float:
    val = data.get(key, "0.0")
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def _calc_density(population: int, tract_id: str) -> float:
    """Estimate population density per sq mile from tract area.
    This is a rough estimate — real density requires land-area data.
    """
    if population == 0:
        return 0.0
    # Average tract area: ~40 sq miles in rural, ~2 sq miles in urban
    # For now, return population as-is (caller can interpret)
    return float(population)


def _calc_diversity_index(
    white: int, black: int, hispanic: int, asian: int,
    total: int,
) -> float:
    """Simpson's Diversity Index (0-1). 1 = perfectly diverse."""
    if total == 0:
        return 0.0
    proportions = []
    for val in [white, black, hispanic, asian]:
        if val > 0:
            proportions.append(val / total)
    sum_sq = sum(p ** 2 for p in proportions)
    return 1.0 - sum_sq
