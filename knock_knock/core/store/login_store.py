from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

# Long enough to walk to another device and open the mail, short enough that a
# link sitting in an old inbox is not a standing key to the account.
TOKEN_TTL_SECONDS = 15 * 60

# A fresh link invalidates earlier ones, so a forwarded or leaked older email
# stops working the moment the real owner asks for a new link.
INVALIDATE_PRIOR_ON_ISSUE = True


def hash_token(token: str) -> str:
    """Tokens are stored hashed so a copy of the database is not a set of keys."""
    return hashlib.sha256(token.encode()).hexdigest()


class LoginTokenStore:
    """
    Single-use, short-lived sign-in tokens for magic links.

    Deliberately not the stateless HMAC used for session tokens: a magic link
    must be consumable exactly once, and statelessness makes that impossible —
    a forwarded email, a mail scanner, or a browser prefetch would each be able
    to replay it for the whole of its lifetime.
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
            CREATE TABLE IF NOT EXISTS login_tokens (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL,
                consumed_at REAL
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_login_user ON login_tokens(user_id)"
        )
        conn.commit()
        conn.close()

    def issue(self, user_id: str, ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
        """Mint a token, returning the plaintext exactly once — only its hash is kept."""
        if INVALIDATE_PRIOR_ON_ISSUE:
            self._conn.execute(
                "DELETE FROM login_tokens WHERE user_id = ? AND consumed_at IS NULL",
                (user_id,),
            )

        token = secrets.token_urlsafe(32)
        now = time.time()
        self._conn.execute(
            """INSERT INTO login_tokens (token_hash, user_id, created_at, expires_at)
               VALUES (?, ?, ?, ?)""",
            (hash_token(token), user_id, now, now + ttl_seconds),
        )
        self._conn.commit()
        return token

    def consume(self, token: str) -> Optional[str]:
        """
        Redeem a token, returning its user_id, or None if it is unknown,
        expired, or already used. Consumption is a conditional UPDATE so two
        simultaneous redemptions cannot both succeed.
        """
        if not token:
            return None

        now = time.time()
        cur = self._conn.execute(
            """UPDATE login_tokens SET consumed_at = ?
               WHERE token_hash = ? AND consumed_at IS NULL AND expires_at > ?""",
            (now, hash_token(token), now),
        )
        self._conn.commit()
        if cur.rowcount != 1:
            return None

        row = self._conn.execute(
            "SELECT user_id FROM login_tokens WHERE token_hash = ?", (hash_token(token),)
        ).fetchone()
        return row["user_id"] if row else None

    def purge_expired(self, keep_consumed_seconds: float = 86400) -> int:
        """Drop tokens that can no longer be used."""
        now = time.time()
        cur = self._conn.execute(
            """DELETE FROM login_tokens
               WHERE (consumed_at IS NULL AND expires_at <= ?)
                  OR (consumed_at IS NOT NULL AND consumed_at <= ?)""",
            (now, now - keep_consumed_seconds),
        )
        self._conn.commit()
        return cur.rowcount

    def outstanding_for(self, user_id: str) -> int:
        return self._conn.execute(
            """SELECT COUNT(*) FROM login_tokens
               WHERE user_id = ? AND consumed_at IS NULL AND expires_at > ?""",
            (user_id, time.time()),
        ).fetchone()[0]
