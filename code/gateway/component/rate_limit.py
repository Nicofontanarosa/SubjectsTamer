"""Fixed-window rate limiting shared across Gunicorn workers."""

import sqlite3
import time
from contextlib import closing

from .config import RATE_LIMIT_DB, RATE_WINDOW


def consume_attempt(client, operation, limit):
    # Use the actual peer address, not client-controlled X-Forwarded-For.
    # The window is fixed; a rejected request never extends it.
    now = int(time.time())
    window_end = (now // RATE_WINDOW + 1) * RATE_WINDOW
    with closing(sqlite3.connect(RATE_LIMIT_DB, timeout=3)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            client TEXT NOT NULL, operation TEXT NOT NULL,
            expires_at INTEGER NOT NULL, count INTEGER NOT NULL,
            PRIMARY KEY(client, operation)
        )""")
        db.execute("DELETE FROM attempts WHERE expires_at <= ?", (now,))
        row = db.execute(
            "SELECT count FROM attempts WHERE client = ? AND operation = ?",
            (client, operation),
        ).fetchone()
        if row is not None and row[0] >= limit:
            return window_end - now
        db.execute("""INSERT INTO attempts VALUES (?, ?, ?, 1)
            ON CONFLICT(client, operation) DO UPDATE SET count = count + 1""",
            (client, operation, window_end),
        )
    return 0
