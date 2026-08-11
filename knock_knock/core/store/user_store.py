from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Optional

from knock_knock.core.model import UserProfile, SignupTier


class UserStore:
    """SQLite-backed user profile store."""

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
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE,
                zip_code TEXT,
                census_tract_id TEXT,
                signup_tier TEXT,
                email_verified INTEGER DEFAULT 0,
                age_bracket TEXT,
                income_tier INTEGER,
                family_status TEXT,
                preferences TEXT,
                serendipity_slider REAL,
                census TEXT,
                knocked_recently TEXT,
                feedback_count INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS zip_to_tract (
                zip_code TEXT,
                tract_id TEXT,
                PRIMARY KEY (zip_code, tract_id)
            )
        """)
        # Added after the table shipped, so bring existing databases forward
        # rather than requiring a wipe.
        columns = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
        if "email_verified" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER DEFAULT 0")
        conn.commit()
        conn.close()

    def save(self, user: UserProfile) -> UserProfile:
        self._conn.execute("""
            INSERT OR REPLACE INTO users
            (id, email, zip_code, census_tract_id, signup_tier,
             email_verified, age_bracket, income_tier, family_status, preferences,
             serendipity_slider, census, knocked_recently, feedback_count,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user.id, user.email, user.zip_code, user.census_tract_id,
            user.signup_tier.value, 1 if user.email_verified else 0,
            user.age_bracket, user.income_tier,
            user.family_status, json.dumps(user.preferences.__dict__),
            user.serendipity_slider,
            json.dumps(user.census.to_dict()) if user.census else None,
            json.dumps(user.knocked_recently), user.feedback_count,
            user.created_at, user.updated_at,
        ))
        self._conn.commit()
        return user

    def get(self, user_id: str) -> Optional[UserProfile]:
        row = self._conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        return self._row_to_user(row) if row else None

    def get_by_email(self, email: str) -> Optional[UserProfile]:
        row = self._conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        return self._row_to_user(row) if row else None

    def list_by_tract(self, tract_id: str) -> list[UserProfile]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE census_tract_id = ?", (tract_id,)
        ).fetchall()
        return [self._row_to_user(r) for r in rows if r]

    def list_by_zip(self, zip_code: str) -> list[UserProfile]:
        rows = self._conn.execute(
            "SELECT * FROM users WHERE zip_code = ?", (zip_code,)
        ).fetchall()
        return [self._row_to_user(r) for r in rows if r]

    def all_users(self) -> list[UserProfile]:
        rows = self._conn.execute("SELECT * FROM users").fetchall()
        return [self._row_to_user(r) for r in rows if r]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def record_zip_tract(self, zip_code: str, tract_id: str):
        self._conn.execute(
            "INSERT OR IGNORE INTO zip_to_tract (zip_code, tract_id) VALUES (?, ?)",
            (zip_code, tract_id),
        )
        self._conn.commit()

    def mapped_zip_count(self) -> int:
        """
        How many distinct ZIPs can currently be resolved to a census tract.

        Surfaced in /api/health because a zero here is the difference between
        census enrichment working and silently doing nothing for every signup.
        """
        return self._conn.execute(
            "SELECT COUNT(DISTINCT zip_code) FROM zip_to_tract"
        ).fetchone()[0]

    def tract_for_zip(self, zip_code: str) -> list[str]:
        rows = self._conn.execute(
            "SELECT tract_id FROM zip_to_tract WHERE zip_code = ?", (zip_code,)
        ).fetchall()
        return [r[0] for r in rows]

    def _row_to_user(self, row: sqlite3.Row) -> UserProfile:
        data = dict(row)
        data["signup_tier"] = SignupTier(data["signup_tier"])
        prefs = json.loads(data.pop("preferences", "{}") or "{}")
        data["preferences"] = prefs
        census_raw = data.pop("census", None)
        from knock_knock.core.model.user import (
            UserPreferences, CensusEnrichment,
        )
        data["knocked_recently"] = json.loads(data.get("knocked_recently", "[]") or "[]")
        # Rebuild UserProfile from row
        user = UserProfile(
            id=data["id"],
            email=data["email"],
            zip_code=data["zip_code"],
            census_tract_id=data["census_tract_id"],
            signup_tier=data["signup_tier"],
            email_verified=bool(data.get("email_verified", 0)),
            age_bracket=data["age_bracket"],
            income_tier=data["income_tier"],
            family_status=data["family_status"],
            preferences=UserPreferences(**prefs),
            serendipity_slider=data["serendipity_slider"],
            census=CensusEnrichment(**json.loads(census_raw)) if census_raw else None,
            knocked_recently=data["knocked_recently"],
            feedback_count=data["feedback_count"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )
        return user
