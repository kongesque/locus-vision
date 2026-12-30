"""SQLite database for users, cameras, video tasks and settings."""

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import aiosqlite

from config import DEFAULT_MODEL, settings

USER_COLUMNS = "id, email, name, role, is_active, created_at"


@asynccontextmanager
async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    async with aiosqlite.connect(settings.database_path) as db:
        db.row_factory = sqlite3.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")
        yield db


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    name        TEXT    NOT NULL,
    password_hash TEXT  NOT NULL,
    role        TEXT    NOT NULL DEFAULT 'viewer',
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT    PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);

-- Default app settings
INSERT OR IGNORE INTO app_settings (key, value) VALUES ('allow_signup', 'false');

CREATE TABLE IF NOT EXISTS video_tasks (
    id            TEXT    PRIMARY KEY,
    filename      TEXT    NOT NULL,
    name          TEXT    NULL,
    status        TEXT    NOT NULL DEFAULT 'pending',
    progress      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    completed_at  TEXT    NULL,
    duration      TEXT    NULL,
    format        TEXT    NULL,
    model_name    TEXT    NULL,
    fps           INTEGER NULL DEFAULT 12,
    confidence_threshold REAL NULL DEFAULT 0.25,
    total_count   INTEGER NULL,
    zone_counts   TEXT    NULL,
    zones         TEXT    NULL,
    classes       TEXT    NULL,
    error_message TEXT    NULL
);

CREATE TABLE IF NOT EXISTS cameras (
    id          TEXT    PRIMARY KEY,
    name        TEXT    NOT NULL,
    type        TEXT    NOT NULL DEFAULT 'rtsp',
    url         TEXT    NULL,
    device_id   TEXT    NULL,
    model_name  TEXT    NOT NULL,
    fps         INTEGER NOT NULL DEFAULT 10,
    confidence_threshold REAL NOT NULL DEFAULT 0.25,
    status      TEXT    NOT NULL DEFAULT 'active',
    zones       TEXT    NULL,
    classes     TEXT    NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS livestream_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id  TEXT    NOT NULL,
    type       TEXT    NOT NULL,
    message    TEXT    NOT NULL,
    zone       TEXT    NULL,
    timestamp  REAL    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_livestream_events_camera
    ON livestream_events(camera_id, timestamp DESC);
"""

# Columns that databases from old versions may not have
NEW_COLUMNS = {
    "video_tasks": {
        "progress": "INTEGER NOT NULL DEFAULT 0",
        "zones": "TEXT NULL",
        "classes": "TEXT NULL",
        "error_message": "TEXT NULL",
        "name": "TEXT NULL",
        "fps": "INTEGER NULL DEFAULT 12",
        "confidence_threshold": "REAL NULL DEFAULT 0.25",
    },
    "cameras": {
        "updated_at": "TEXT NULL",
        "fps": "INTEGER NOT NULL DEFAULT 10",
        "confidence_threshold": "REAL NOT NULL DEFAULT 0.25",
    },
}


async def _columns(db: aiosqlite.Connection, table: str) -> set[str]:
    cursor = await db.execute(f"PRAGMA table_info({table})")
    return {row["name"] for row in await cursor.fetchall()}


async def init_db() -> None:
    """Create missing tables and columns."""
    async with get_db() as db:
        if "refresh_token_hash" in await _columns(db, "sessions"):
            await db.execute("DROP TABLE sessions")  # old sign-ins, users sign in again
        await db.executescript(SCHEMA)
        await db.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('default_model', ?)",
            (DEFAULT_MODEL,),
        )
        for table, columns in NEW_COLUMNS.items():
            existing = await _columns(db, table)
            for column, definition in columns.items():
                if column not in existing:
                    await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        await db.commit()


async def has_users() -> bool:
    async with get_db() as db:
        cursor = await db.execute("SELECT 1 FROM users LIMIT 1")
        return await cursor.fetchone() is not None


async def get_user(user_id: int) -> dict | None:
    async with get_db() as db:
        cursor = await db.execute(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_app_setting(key: str) -> str:
    async with get_db() as db:
        cursor = await db.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
        row = await cursor.fetchone()
        return row["value"] if row else ""


async def set_app_setting(key: str, value: str) -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, value)
        )
        await db.commit()
