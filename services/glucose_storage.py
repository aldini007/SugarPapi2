import sqlite3
import os
import time
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "glucose.db")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp INTEGER NOT NULL UNIQUE,
                value     INTEGER NOT NULL,
                trend     TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON readings (timestamp)")


def insert(timestamp: int, value: int, trend: Optional[str]) -> None:
    with _get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO readings (timestamp, value, trend) VALUES (?, ?, ?)",
            (timestamp, value, trend),
        )


def backfill(readings: list) -> None:
    with _get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO readings (timestamp, value, trend) VALUES (?, ?, ?)",
            [(int(r.time.timestamp()), r.value, r.trend_description) for r in readings],
        )


def get_range(hours: int) -> list[dict]:
    since = int(time.time()) - hours * 3600
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT timestamp, value, trend FROM readings WHERE timestamp >= ? ORDER BY timestamp ASC",
            (since,),
        ).fetchall()
    return [{"timestamp": r["timestamp"], "value": r["value"], "trend": r["trend"]} for r in rows]


def latest() -> Optional[dict]:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT timestamp, value, trend FROM readings ORDER BY timestamp DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return None
    return {"timestamp": row["timestamp"], "value": row["value"], "trend": row["trend"]}
