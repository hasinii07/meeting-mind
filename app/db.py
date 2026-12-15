import json
import os
import sqlite3
from pathlib import Path


def _database_path() -> str:
    # Serverless deployments have a read-only application directory.
    # /tmp is writable, but it is ephemeral between function instances.
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV") or os.getenv("VERCEL_URL"):
        return "/tmp/meetingmind.db"
    return os.getenv("DATABASE_PATH", "meetingmind.db")


def connect():
    path = _database_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    """Idempotently create the schema; safe to call from each serverless request."""
    with connect() as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                transcript TEXT NOT NULL,
                result_json TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )


def save_meeting(title, transcript, result):
    init_db()
    with connect() as con:
        cursor = con.execute(
            "INSERT INTO meetings(title, transcript, result_json) VALUES (?, ?, ?)",
            (title, transcript, json.dumps(result, ensure_ascii=False)),
        )
        return cursor.lastrowid


def list_meetings():
    init_db()
    with connect() as con:
        return [
            dict(row)
            for row in con.execute(
                "SELECT id, title, approved, created_at FROM meetings ORDER BY id DESC"
            )
        ]


def get_meeting(meeting_id):
    init_db()
    with connect() as con:
        row = con.execute(
            "SELECT * FROM meetings WHERE id = ?", (meeting_id,)
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["result"] = json.loads(result.pop("result_json"))
        return result


def approve_meeting(meeting_id):
    init_db()
    with connect() as con:
        cursor = con.execute(
            "UPDATE meetings SET approved = 1 WHERE id = ?", (meeting_id,)
        )
        return cursor.rowcount > 0
