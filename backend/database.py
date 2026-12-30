"""The SQLite database: users, cameras, videos, settings and what the cameras saw."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from config import DEFAULT_MODEL, settings

USER_COLUMNS = "id, email, name, role, is_active, created_at"
# These hold JSON. Rows have the parsed value.
JSON_COLUMNS = {"zones": "[]", "classes": "[]", "zone_counts": "{}"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    name          TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'viewer',
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT    PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS video_tasks (
    id                   TEXT    PRIMARY KEY,
    filename             TEXT    NOT NULL,
    name                 TEXT    NULL,
    status               TEXT    NOT NULL,
    progress             INTEGER NOT NULL DEFAULT 0,
    created_at           TEXT    NOT NULL DEFAULT (datetime('now')),
    completed_at         TEXT    NULL,
    duration             TEXT    NULL,
    model_name           TEXT    NULL,
    fps                  INTEGER NULL,
    confidence_threshold REAL    NULL,
    zones                TEXT    NULL,
    classes              TEXT    NULL,
    zone_counts          TEXT    NULL,
    total_count          INTEGER NULL,
    error_message        TEXT    NULL
);

CREATE TABLE IF NOT EXISTS cameras (
    id                   TEXT    PRIMARY KEY,
    name                 TEXT    NOT NULL,
    url                  TEXT    NULL,
    device_id            TEXT    NULL,
    model_name           TEXT    NOT NULL,
    fps                  INTEGER NOT NULL DEFAULT 10,
    confidence_threshold REAL    NOT NULL DEFAULT 0.25,
    status               TEXT    NOT NULL,
    zones                TEXT    NULL,
    classes              TEXT    NULL,
    created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Messages of the activity feed
CREATE TABLE IF NOT EXISTS livestream_events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id TEXT    NOT NULL,
    type      TEXT    NOT NULL,
    message   TEXT    NOT NULL,
    zone      TEXT    NULL,
    timestamp REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_livestream_events_camera
    ON livestream_events(camera_id, timestamp DESC);

-- One row for each object that was in a zone or crossed a line
CREATE TABLE IF NOT EXISTS visits (
    camera_id TEXT NOT NULL,
    zone_id   TEXT NOT NULL,
    time      REAL NOT NULL, -- when it came
    seconds   REAL NULL,     -- how long it stayed in a zone
    direction TEXT NULL      -- "in" or "out" for lines
);
CREATE INDEX IF NOT EXISTS idx_visits_time ON visits(time);

-- How often objects were in each cell of the picture, by hour
CREATE TABLE IF NOT EXISTS heatmap (
    camera_id TEXT    NOT NULL,
    hour      INTEGER NOT NULL, -- hours since 1970
    cell      INTEGER NOT NULL,
    count     INTEGER NOT NULL,
    PRIMARY KEY (camera_id, hour, cell)
) WITHOUT ROWID;
"""

# Columns that databases from old versions may not have
NEW_COLUMNS = {
    "video_tasks": {
        "progress": "INTEGER NOT NULL DEFAULT 0",
        "zones": "TEXT NULL",
        "classes": "TEXT NULL",
        "error_message": "TEXT NULL",
        "name": "TEXT NULL",
        "fps": "INTEGER NULL",
        "confidence_threshold": "REAL NULL",
    },
    "cameras": {
        "fps": "INTEGER NOT NULL DEFAULT 10",
        "confidence_threshold": "REAL NOT NULL DEFAULT 0.25",
    },
}


def _row(cursor: sqlite3.Cursor, values: tuple) -> dict:
    row = {column[0]: value for column, value in zip(cursor.description, values)}
    for column, empty in JSON_COLUMNS.items():
        if column in row:
            row[column] = json.loads(row[column] or empty)
    return row


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """
    A connection for one task. Rows are dicts.
    Changes are saved at the end, or undone after an error.
    """
    conn = sqlite3.connect(settings.database_path, timeout=30)
    conn.row_factory = _row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")  # fewer writes, still safe with WAL
        with conn:
            yield conn
    finally:
        conn.close()


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def init_db() -> None:
    """Create missing tables and columns."""
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        if "refresh_token_hash" in _columns(conn, "sessions"):
            conn.execute("DROP TABLE sessions")  # old sign-ins, users sign in again
        conn.executescript(SCHEMA)
        for table, columns in NEW_COLUMNS.items():
            existing = _columns(conn, table)
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.executemany(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
            [("allow_signup", "false"), ("default_model", DEFAULT_MODEL), ("webhook_url", "")],
        )


def insert(conn: sqlite3.Connection, table: str, values: dict) -> None:
    columns, marks = ", ".join(values), ", ".join("?" * len(values))
    conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", _to_sql(values))


def update(conn: sqlite3.Connection, table: str, row_id: str | int, values: dict) -> bool:
    """False if there is no such row."""
    columns = ", ".join(f"{column} = ?" for column in values)
    cursor = conn.execute(f"UPDATE {table} SET {columns} WHERE id = ?", (*_to_sql(values), row_id))
    return cursor.rowcount > 0


def _to_sql(values: dict) -> tuple:
    return tuple(json.dumps(v) if k in JSON_COLUMNS else v for k, v in values.items())


def get_app_setting(key: str) -> str:
    with connect() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return row["value"]


def set_app_setting(key: str, value: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE app_settings SET value = ? WHERE key = ?", (value, key))
