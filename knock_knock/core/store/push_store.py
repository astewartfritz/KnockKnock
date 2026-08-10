from __future__ import annotations

import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


class PushStore:
    """
    Web Push subscriptions and last-known user locations.

    Locations live here rather than on UserProfile so the user schema stays
    about who someone is, not where they last were. The sweep needs them to
    evaluate people while their app is closed — without a stored location a
    push subscription has nothing to trigger it.
    """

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
            CREATE TABLE IF NOT EXISTS push_subscriptions (
                endpoint TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL,
                created_at TEXT,
                last_success_at TEXT,
                failure_count INTEGER DEFAULT 0
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_push_user ON push_subscriptions(user_id)"
        )
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_locations (
                user_id TEXT PRIMARY KEY,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                updated_at REAL NOT NULL
            )
        """)
        conn.commit()
        conn.close()

    # ── Subscriptions ──

    def save_subscription(self, user_id: str, subscription: dict) -> bool:
        """
        Store a browser PushSubscription. Returns False if it is malformed.

        Keyed on endpoint, so re-subscribing the same browser updates the row
        rather than accumulating duplicates that would double-notify.
        """
        endpoint = (subscription or {}).get("endpoint", "")
        keys = (subscription or {}).get("keys") or {}
        p256dh, auth = keys.get("p256dh", ""), keys.get("auth", "")
        if not (endpoint and p256dh and auth):
            return False

        self._conn.execute("""
            INSERT INTO push_subscriptions
                (endpoint, user_id, p256dh, auth, created_at, failure_count)
            VALUES (?, ?, ?, ?, ?, 0)
            ON CONFLICT(endpoint) DO UPDATE SET
                user_id = excluded.user_id,
                p256dh = excluded.p256dh,
                auth = excluded.auth,
                failure_count = 0
        """, (endpoint, user_id, p256dh, auth, datetime.now(timezone.utc).isoformat()))
        self._conn.commit()
        return True

    def _row_to_subscription(self, row: sqlite3.Row) -> dict:
        return {
            "endpoint": row["endpoint"],
            "keys": {"p256dh": row["p256dh"], "auth": row["auth"]},
        }

    def subscriptions_for(self, user_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM push_subscriptions WHERE user_id = ?", (user_id,)
        ).fetchall()
        return [self._row_to_subscription(r) for r in rows]

    def subscribed_user_ids(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT DISTINCT user_id FROM push_subscriptions"
        ).fetchall()
        return [r["user_id"] for r in rows]

    def count_for(self, user_id: str) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM push_subscriptions WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

    def delete_subscription(self, endpoint: str) -> bool:
        cur = self._conn.execute(
            "DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,)
        )
        self._conn.commit()
        return cur.rowcount > 0

    def delete_all_for(self, user_id: str) -> int:
        cur = self._conn.execute(
            "DELETE FROM push_subscriptions WHERE user_id = ?", (user_id,)
        )
        self._conn.commit()
        return cur.rowcount

    def record_success(self, endpoint: str):
        self._conn.execute(
            """UPDATE push_subscriptions
               SET last_success_at = ?, failure_count = 0 WHERE endpoint = ?""",
            (datetime.now(timezone.utc).isoformat(), endpoint),
        )
        self._conn.commit()

    def record_failure(self, endpoint: str):
        self._conn.execute(
            "UPDATE push_subscriptions SET failure_count = failure_count + 1 WHERE endpoint = ?",
            (endpoint,),
        )
        self._conn.commit()

    # ── Last-known location ──

    def record_location(self, user_id: str, lat: float, lng: float):
        self._conn.execute("""
            INSERT INTO user_locations (user_id, lat, lng, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                lat = excluded.lat, lng = excluded.lng, updated_at = excluded.updated_at
        """, (user_id, lat, lng, time.time()))
        self._conn.commit()

    def get_location(self, user_id: str) -> Optional[tuple[float, float]]:
        row = self._conn.execute(
            "SELECT lat, lng FROM user_locations WHERE user_id = ?", (user_id,)
        ).fetchone()
        return (row["lat"], row["lng"]) if row else None

    def recent_locations(self, within_seconds: float = 86400) -> dict[str, tuple[float, float]]:
        """
        Locations seen recently enough to still be worth acting on.

        A stale fix would push someone about a place they left days ago, so
        the sweep only considers users seen inside this window.
        """
        cutoff = time.time() - within_seconds
        rows = self._conn.execute(
            "SELECT user_id, lat, lng FROM user_locations WHERE updated_at >= ?", (cutoff,)
        ).fetchall()
        return {r["user_id"]: (r["lat"], r["lng"]) for r in rows}
