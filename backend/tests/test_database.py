import sqlite3

import pytest

from database import connect, insert


def test_errors_undo_all_changes():
    setting = {"key": "a", "value": "b"}
    with pytest.raises(sqlite3.IntegrityError), connect() as conn:
        insert(conn, "app_settings", setting)
        insert(conn, "app_settings", setting)
    with connect() as conn:
        assert conn.execute("SELECT * FROM app_settings WHERE key = 'a'").fetchall() == []
