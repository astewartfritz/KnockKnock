from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

from knock_knock.core.model import Knock


class KnockStore:
    """
    SQLite-backed store for dispatched knocks and per-user event cooldowns.

    Both used to live in in-memory dicts, which meant a restart wiped knock
    history, every feedback signal the trainer learns from, and the 7-day
    anti-spam cooldowns (so users got re-knocked for the same event after
    any deploy).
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
            CREATE TABLE IF NOT EXISTS knocks (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                event_id TEXT,
                triggered_by TEXT,
                channel TEXT,
                precision_score REAL,
                serendipity_score REAL,
                cluster_id TEXT,
                explain_text TEXT,
                delivered_at TEXT,
                seen_at TEXT,
                feedback TEXT,
                feedback_at TEXT,
                feedback_value REAL,
                created_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_knock_user ON knocks(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_knock_event ON knocks(event_id)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS knock_cooldowns (
                user_id TEXT,
                event_id TEXT,
                expires_at REAL,
                PRIMARY KEY (user_id, event_id)
            )
        """)
        conn.commit()
        conn.close()

    # ── Knocks ──

    def save(self, knock: Knock) -> Knock:
        self._conn.execute("""
            INSERT OR REPLACE INTO knocks
            (id, user_id, event_id, triggered_by, channel, precision_score,
             serendipity_score, cluster_id, explain_text, delivered_at,
             seen_at, feedback, feedback_at, feedback_value, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            knock.id, knock.user_id, knock.event_id, knock.triggered_by,
            knock.channel, knock.precision_score, knock.serendipity_score,
            knock.cluster_id, knock.explain_text, knock.delivered_at,
            knock.seen_at, knock.feedback, knock.feedback_at,
            knock.feedback_value, knock.created_at,
        ))
        self._conn.commit()
        return knock

    def get(self, knock_id: str) -> Optional[Knock]:
        row = self._conn.execute(
            "SELECT * FROM knocks WHERE id = ?", (knock_id,)
        ).fetchone()
        return Knock.from_dict(dict(row)) if row else None

    def list_for_user(self, user_id: str, limit: int = 100) -> list[Knock]:
        rows = self._conn.execute(
            "SELECT * FROM knocks WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [Knock.from_dict(dict(r)) for r in rows]

    def pending(self) -> list[Knock]:
        rows = self._conn.execute(
            "SELECT * FROM knocks WHERE delivered_at IS NULL"
        ).fetchall()
        return [Knock.from_dict(dict(r)) for r in rows]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM knocks").fetchone()[0]

    # ── Derived cluster learning ──
    #
    # Every knock already records the cluster it was scored for, the feedback
    # the user gave, and that signal's value. That makes the knocks table the
    # durable record of what each cluster has learned, so cluster statistics
    # are aggregated from it on demand rather than kept as mutable counters
    # that a restart would discard.

    def cluster_totals(self) -> dict[str, dict[str, int]]:
        """Knock and conversion counts per cluster."""
        rows = self._conn.execute("""
            SELECT cluster_id,
                   COUNT(*) AS knocks,
                   SUM(CASE WHEN feedback = 'went_liked' THEN 1 ELSE 0 END) AS conversions
            FROM knocks
            WHERE cluster_id IS NOT NULL AND cluster_id != ''
            GROUP BY cluster_id
        """).fetchall()
        return {
            r["cluster_id"]: {
                "knock_count": r["knocks"],
                "conversion_count": r["conversions"] or 0,
            }
            for r in rows
        }

    def cluster_category_signal(self) -> dict[str, dict[str, float]]:
        """
        Net feedback per (cluster, event category).

        Summing feedback_value means a cluster learns from rejection as well
        as approval — the old in-place version only ever nudged categories
        upward on a 'went_liked'.
        """
        rows = self._conn.execute("""
            SELECT k.cluster_id AS cluster_id,
                   e.category AS category,
                   SUM(k.feedback_value) AS signal
            FROM knocks k
            JOIN events e ON e.id = k.event_id
            WHERE k.cluster_id IS NOT NULL AND k.cluster_id != ''
              AND k.feedback IS NOT NULL
            GROUP BY k.cluster_id, e.category
        """).fetchall()

        signal: dict[str, dict[str, float]] = {}
        for row in rows:
            signal.setdefault(row["cluster_id"], {})[row["category"]] = row["signal"] or 0.0
        return signal

    # ── Cooldowns ──

    def set_cooldown(self, user_id: str, event_id: str, hours: int = 168):
        self._conn.execute(
            """INSERT OR REPLACE INTO knock_cooldowns (user_id, event_id, expires_at)
               VALUES (?, ?, ?)""",
            (user_id, event_id, time.time() + (hours * 3600)),
        )
        self._conn.commit()

    def is_on_cooldown(self, user_id: str, event_id: str) -> bool:
        row = self._conn.execute(
            "SELECT expires_at FROM knock_cooldowns WHERE user_id = ? AND event_id = ?",
            (user_id, event_id),
        ).fetchone()
        return bool(row) and time.time() < row["expires_at"]

    def active_cooldown_event_ids(self, user_id: str) -> set[str]:
        """All events this user is still on cooldown for — one query per evaluation
        instead of one per candidate event."""
        rows = self._conn.execute(
            "SELECT event_id FROM knock_cooldowns WHERE user_id = ? AND expires_at > ?",
            (user_id, time.time()),
        ).fetchall()
        return {r["event_id"] for r in rows}

    def clear_cooldowns(self, user_id: str):
        self._conn.execute("DELETE FROM knock_cooldowns WHERE user_id = ?", (user_id,))
        self._conn.commit()

    def purge_expired_cooldowns(self) -> int:
        cur = self._conn.execute(
            "DELETE FROM knock_cooldowns WHERE expires_at <= ?", (time.time(),)
        )
        self._conn.commit()
        return cur.rowcount
