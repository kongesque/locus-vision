import sqlite3

import pytest

from config import settings
from database import connect, init_db, insert


def test_old_databases_get_the_new_columns(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    with sqlite3.connect(settings.database_path) as conn:
        conn.execute("CREATE TABLE cameras (id TEXT PRIMARY KEY, name TEXT, status TEXT)")
        conn.execute("CREATE TABLE sessions (id INTEGER, refresh_token_hash TEXT)")
        conn.execute("INSERT INTO cameras VALUES ('a', 'Gate', 'active')")
    init_db()
    init_db()  # nothing left to do
    with connect() as conn:
        assert conn.execute("SELECT fps, confidence_threshold FROM cameras").fetchall() == [
            {"fps": 10, "confidence_threshold": 0.25}
        ]


def test_errors_undo_all_changes():
    video = {"id": "a", "filename": "a.mp4", "status": "pending"}
    with pytest.raises(sqlite3.IntegrityError), connect() as conn:
        insert(conn, "video_tasks", video)
        insert(conn, "video_tasks", video)
    with connect() as conn:
        assert conn.execute("SELECT * FROM video_tasks").fetchall() == []
