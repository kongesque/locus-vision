import sqlite3

import pytest

from config import settings
from database import connect, insert


def test_errors_undo_all_changes():
    setting = {"key": "a", "value": "b"}
    with pytest.raises(sqlite3.IntegrityError), connect() as conn:
        insert(conn, "app_settings", setting)
        insert(conn, "app_settings", setting)
    with connect() as conn:
        assert conn.execute("SELECT * FROM app_settings WHERE key = 'a'").fetchall() == []


def test_only_the_owner_can_read_the_file():
    assert settings.database_path.stat().st_mode & 0o777 == 0o600
