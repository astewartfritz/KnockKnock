from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Optional

from knock_knock.core.model import Event


class EventStore:
    """SQLite-backed event/place store."""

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
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                owner_id TEXT,
                name TEXT,
                description TEXT,
                category TEXT,
                price_tier INTEGER,
                location_name TEXT,
                address TEXT,
                geo_fence TEXT,
                time_start TEXT,
                time_end TEXT,
                repeat TEXT,
                target_demographics TEXT,
                tags TEXT,
                image_url TEXT,
                website TEXT,
                knock_count INTEGER,
                conversion_count INTEGER,
                is_active INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_event_category ON events(category)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_event_owner ON events(owner_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_event_active ON events(is_active)
        """)
        conn.commit()
        conn.close()

    def save(self, event: Event) -> Event:
        self._conn.execute("""
            INSERT OR REPLACE INTO events
            (id, owner_id, name, description, category, price_tier,
             location_name, address, geo_fence, time_start, time_end,
             repeat, target_demographics, tags, image_url, website,
             knock_count, conversion_count, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            event.id, event.owner_id, event.name, event.description,
            event.category, event.price_tier, event.location_name,
            event.address,
            json.dumps(event.geo_fence.to_dict()) if event.geo_fence else None,
            event.time_start, event.time_end, event.repeat,
            json.dumps(event.target_demographics.to_dict()),
            json.dumps(event.tags), event.image_url, event.website,
            event.knock_count, event.conversion_count,
            1 if event.is_active else 0,
            event.created_at, event.updated_at,
        ))
        self._conn.commit()
        return event

    def get(self, event_id: str) -> Optional[Event]:
        row = self._conn.execute(
            "SELECT * FROM events WHERE id = ?", (event_id,)
        ).fetchone()
        return self._row_to_event(row) if row else None

    def list_active(
        self, category: str = "", limit: int = 100, include_expired: bool = False
    ) -> list[Event]:
        """
        Events eligible to be knocked on or discovered.

        Expiry is evaluated in Python rather than SQL because time_end is a
        free-form ISO string that may carry any offset, which a lexicographic
        comparison would get wrong. The limit is therefore applied after
        filtering, so a page of results is never short because expired events
        used up its slots.
        """
        query = "SELECT * FROM events WHERE is_active = 1"
        params: list = []
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY created_at DESC"

        rows = self._conn.execute(query, params).fetchall()
        events = (self._row_to_event(r) for r in rows)
        if not include_expired:
            events = (e for e in events if not e.is_expired())

        results = []
        for event in events:
            results.append(event)
            if len(results) >= limit:
                break
        return results

    def list_by_owner(self, owner_id: str) -> list[Event]:
        rows = self._conn.execute(
            "SELECT * FROM events WHERE owner_id = ? ORDER BY created_at DESC",
            (owner_id,),
        ).fetchall()
        return [self._row_to_event(r) for r in rows]

    def search(self, query: str = "", category: str = "",
               price_max: int = 4, limit: int = 50) -> list[Event]:
        sql = "SELECT * FROM events WHERE is_active = 1"
        params = []
        if query:
            sql += " AND (name LIKE ? OR description LIKE ? OR tags LIKE ?)"
            params.extend([f"%{query}%"] * 3)
        if category:
            sql += " AND category = ?"
            params.append(category)
        sql += " AND price_tier <= ?"
        params.append(price_max)
        sql += " ORDER BY created_at DESC"
        rows = self._conn.execute(sql, params).fetchall()

        results = []
        for row in rows:
            event = self._row_to_event(row)
            if event.is_expired():
                continue
            results.append(event)
            if len(results) >= limit:
                break
        return results

    def increment_knock(self, event_id: str):
        self._conn.execute(
            "UPDATE events SET knock_count = knock_count + 1, updated_at = ? WHERE id = ?",
            (__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(), event_id),
        )
        self._conn.commit()

    def increment_conversion(self, event_id: str):
        self._conn.execute(
            "UPDATE events SET conversion_count = conversion_count + 1, updated_at = ? WHERE id = ?",
            (__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(), event_id),
        )
        self._conn.commit()

    def delete(self, event_id: str):
        self._conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        self._conn.commit()

    def _row_to_event(self, row: sqlite3.Row) -> Event:
        data = dict(row)
        data["is_active"] = bool(data["is_active"])
        from knock_knock.core.model import GeoFence, DemographicTag
        gf = data.get("geo_fence")
        if gf:
            data["geo_fence"] = GeoFence.from_dict(json.loads(gf))
        td = data.get("target_demographics")
        if td and isinstance(td, str):
            data["target_demographics"] = DemographicTag.from_dict(json.loads(td))
        tags = data.get("tags")
        if tags and isinstance(tags, str):
            data["tags"] = json.loads(tags)
        return Event(**{k: v for k, v in data.items() if k in Event.__dataclass_fields__})
