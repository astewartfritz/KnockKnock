from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Optional


class TractStore:
    """Census tract data store — ACS data imported from Census Bureau."""

    def __init__(self, db_path: str = ""):
        if not db_path:
            db_path = str(Path.cwd() / "data" / "knock_knock.db")
        self._db_path = db_path
        self._local = threading.local()
        self._init_db()

    @property
    def _conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn") or self._local.conn is None:
            os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
            self._local.conn = sqlite3.connect(self._db_path)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute("PRAGMA journal_mode=WAL")
        return self._local.conn

    def _init_db(self):
        conn = sqlite3.connect(self._db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS census_tracts (
                tract_id TEXT PRIMARY KEY,
                state TEXT,
                county TEXT,
                median_income INTEGER,
                median_age REAL,
                population INTEGER,
                pop_density REAL,
                family_size_avg REAL,
                edu_bachelor_pct REAL,
                home_ownership_pct REAL,
                diversity_index REAL,
                age_18_24 INTEGER,
                age_25_34 INTEGER,
                age_35_44 INTEGER,
                age_45_54 INTEGER,
                age_55_64 INTEGER,
                age_65_plus INTEGER,
                race_white_pct REAL,
                race_black_pct REAL,
                race_hispanic_pct REAL,
                race_asian_pct REAL,
                households INTEGER,
                geometry TEXT,
                imported_at TEXT
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_tract_state ON census_tracts(state)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_tract_income ON census_tracts(median_income)
        """)
        conn.commit()
        conn.close()

    def upsert_tract(self, data: dict):
        self._conn.execute("""
            INSERT OR REPLACE INTO census_tracts
            (tract_id, state, county, median_income, median_age, population,
             pop_density, family_size_avg, edu_bachelor_pct, home_ownership_pct,
             diversity_index, age_18_24, age_25_34, age_35_44, age_45_54,
             age_55_64, age_65_plus, race_white_pct, race_black_pct,
             race_hispanic_pct, race_asian_pct, households, geometry, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["tract_id"], data.get("state"), data.get("county"),
            data.get("median_income"), data.get("median_age"),
            data.get("population"), data.get("pop_density"),
            data.get("family_size_avg"), data.get("edu_bachelor_pct"),
            data.get("home_ownership_pct"), data.get("diversity_index"),
            data.get("age_18_24", 0), data.get("age_25_34", 0),
            data.get("age_35_44", 0), data.get("age_45_54", 0),
            data.get("age_55_64", 0), data.get("age_65_plus", 0),
            data.get("race_white_pct"), data.get("race_black_pct"),
            data.get("race_hispanic_pct"), data.get("race_asian_pct"),
            data.get("households"), data.get("geometry"),
            data.get("imported_at", ""),
        ))
        self._conn.commit()

    def bulk_upsert(self, rows: list[dict]):
        for row in rows:
            self.upsert_tract(row)

    def get_tract(self, tract_id: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT * FROM census_tracts WHERE tract_id = ?", (tract_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_tracts_in_radius(self, tract_id: str, radius_miles: int = 10) -> list[dict]:
        """Get nearby tracts with similar demographic profile."""
        base = self.get_tract(tract_id)
        if not base:
            return []
        income_range = (
            base["median_income"] * 0.7 if base["median_income"] else 0,
            base["median_income"] * 1.3 if base["median_income"] else 999999,
        )
        age_range = (
            max(0, (base["median_age"] or 35) - 5),
            (base["median_age"] or 35) + 5,
        )
        rows = self._conn.execute("""
            SELECT * FROM census_tracts
            WHERE median_income BETWEEN ? AND ?
              AND median_age BETWEEN ? AND ?
            ORDER BY ABS(median_income - ?) ASC
            LIMIT 50
        """, (income_range[0], income_range[1], age_range[0], age_range[1],
              base["median_income"] or 0)).fetchall()
        return [dict(r) for r in rows]

    def search_tracts(self, state: str = "", county: str = "",
                      min_income: int = 0, max_income: int = 999999) -> list[dict]:
        query = "SELECT * FROM census_tracts WHERE 1=1"
        params = []
        if state:
            query += " AND state = ?"
            params.append(state)
        if county:
            query += " AND county = ?"
            params.append(county)
        query += " AND median_income BETWEEN ? AND ?"
        params.extend([min_income, max_income])
        query += " LIMIT 100"
        rows = self._conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def tract_count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM census_tracts").fetchone()[0]
