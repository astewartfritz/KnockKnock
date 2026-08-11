from __future__ import annotations

import os
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class OwnerClaim:
    owner_id: str
    user_id: str
    # Identifies this particular claim. Owner tokens carry it, so releasing or
    # reassigning a name invalidates tokens issued under the previous claim —
    # exactly, without comparing clocks at different resolutions.
    nonce: str
    claimed_at: float
    created_at: float

    def to_dict(self) -> dict:
        return {
            "owner_id": self.owner_id,
            "user_id": self.user_id,
            "claimed_at": self.claimed_at,
        }


class OwnerStore:
    """
    Which account owns each business name.

    Claiming used to mint a token for any string anyone typed, so business
    names were squatter-takes-all. A name is now bound to the account that
    claimed it, and only that account can get a token for it.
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
            CREATE TABLE IF NOT EXISTS event_owners (
                owner_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                nonce TEXT NOT NULL,
                claimed_at REAL NOT NULL,
                created_at REAL NOT NULL
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_owner_user ON event_owners(user_id)"
        )
        conn.commit()
        conn.close()

    def get(self, owner_id: str) -> Optional[OwnerClaim]:
        row = self._conn.execute(
            "SELECT * FROM event_owners WHERE owner_id = ?", (owner_id,)
        ).fetchone()
        if not row:
            return None
        return OwnerClaim(
            owner_id=row["owner_id"],
            user_id=row["user_id"],
            nonce=row["nonce"],
            claimed_at=row["claimed_at"],
            created_at=row["created_at"],
        )

    def claim(self, owner_id: str, user_id: str) -> tuple[bool, Optional[OwnerClaim]]:
        """
        Bind a name to an account.

        Returns (claimed, existing). The INSERT is conditional rather than a
        check-then-write, so two simultaneous first claims cannot both win.
        Re-claiming a name you already hold succeeds and refreshes nothing —
        claimed_at is left alone so existing tokens keep working.
        """
        now = time.time()
        cur = self._conn.execute(
            """INSERT OR IGNORE INTO event_owners
               (owner_id, user_id, nonce, claimed_at, created_at) VALUES (?, ?, ?, ?, ?)""",
            (owner_id, user_id, secrets.token_hex(8), now, now),
        )
        self._conn.commit()
        if cur.rowcount == 1:
            return (True, self.get(owner_id))

        existing = self.get(owner_id)
        if existing and existing.user_id == user_id:
            return (True, existing)
        return (False, existing)

    def release(self, owner_id: str) -> bool:
        """
        Free a name so it can be claimed again.

        Tokens already issued for it stop working, because they carry the
        nonce of a claim that no longer exists.
        """
        cur = self._conn.execute(
            "DELETE FROM event_owners WHERE owner_id = ?", (owner_id,)
        )
        self._conn.commit()
        return cur.rowcount > 0

    def reassign(self, owner_id: str, user_id: str) -> OwnerClaim:
        """Move a name to another account, invalidating the previous holder's tokens."""
        now = time.time()
        existing = self.get(owner_id)
        created = existing.created_at if existing else now
        # A fresh nonce, so the previous holder's tokens stop working at once.
        self._conn.execute(
            """INSERT OR REPLACE INTO event_owners
               (owner_id, user_id, nonce, claimed_at, created_at) VALUES (?, ?, ?, ?, ?)""",
            (owner_id, user_id, secrets.token_hex(8), now, created),
        )
        self._conn.commit()
        return self.get(owner_id)

    def list_for_user(self, user_id: str) -> list[OwnerClaim]:
        rows = self._conn.execute(
            "SELECT * FROM event_owners WHERE user_id = ? ORDER BY created_at", (user_id,)
        ).fetchall()
        return [
            OwnerClaim(
                owner_id=r["owner_id"], user_id=r["user_id"], nonce=r["nonce"],
                claimed_at=r["claimed_at"], created_at=r["created_at"],
            )
            for r in rows
        ]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM event_owners").fetchone()[0]
