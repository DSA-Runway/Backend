"""DSA Runway Session Store.

Provides local SQLite-based persistence for lessons and user sessions.
Allows 'My Lessons' and resume functionality to work out-of-the-box in the demo.
"""

import os
import sqlite3
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DB_PATH = os.path.join(OUTPUT_DIR, "sessions.db")


def _get_conn() -> sqlite3.Connection:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_store():
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id TEXT,
                topic TEXT,
                status TEXT DEFAULT 'created',
                total_frames INTEGER DEFAULT 0,
                current_frame INTEGER DEFAULT 0,
                created_at REAL,
                last_accessed REAL,
                expires_at REAL
            );
            """
        )


try:
    init_store()
except Exception:
    pass


def is_enabled() -> bool:
    return True


def upsert_session(
    session_id: str,
    *,
    user_id: Optional[str] = None,
    topic: Optional[str] = None,
    status: str = "created",
    total_frames: int = 0,
    current_frame: int = 0,
    expires_at: Optional[Any] = None,
):
    now = time.time()
    exp_val = expires_at.timestamp() if hasattr(expires_at, "timestamp") else (now + 86400)
    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, user_id, topic, status, total_frames, current_frame, created_at, last_accessed, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                user_id = coalesce(excluded.user_id, sessions.user_id),
                topic = coalesce(excluded.topic, sessions.topic),
                status = excluded.status,
                total_frames = excluded.total_frames,
                current_frame = excluded.current_frame,
                last_accessed = excluded.last_accessed
            """,
            (session_id, user_id or "guest-user", topic, status, total_frames, current_frame, now, now, exp_val),
        )


def get_session_row(session_id: str) -> Optional[Dict[str, Any]]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        return dict(row) if row else None


def list_sessions_for_user(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY last_accessed DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_session(session_id: str) -> bool:
    with _get_conn() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        return cur.rowcount > 0


def touch_session(session_id: str, current_frame: Optional[int] = None, status: Optional[str] = None):
    now = time.time()
    with _get_conn() as conn:
        conn.execute(
            """
            UPDATE sessions SET
                last_accessed = ?,
                current_frame = coalesce(?, current_frame),
                status = coalesce(?, status)
            WHERE session_id = ?
            """,
            (now, current_frame, status, session_id),
        )
