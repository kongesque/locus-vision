import sqlite3

from config import settings
from database import init_db


async def test_old_databases_get_the_new_columns(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    monkeypatch.setattr(settings, "database_path", path)
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE cameras (id TEXT PRIMARY KEY, name TEXT, status TEXT)")
        conn.execute("CREATE TABLE sessions (id INTEGER, refresh_token_hash TEXT)")
        conn.execute("INSERT INTO cameras VALUES ('a', 'Gate', 'active')")
    await init_db()
    await init_db()  # nothing left to do
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT fps, confidence_threshold FROM cameras").fetchall() == [
            (10, 0.25)
        ]
