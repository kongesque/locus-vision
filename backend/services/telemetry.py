"""DuckDB store for camera events: zone visits, line crossings and object positions."""

from datetime import datetime
from pathlib import Path

import duckdb

from config import settings
from services.analytics_engine import FrameResult

TABLES = {
    "zone_events": (
        "timestamp TIMESTAMP, camera_id VARCHAR, zone_id VARCHAR, "
        "event_type VARCHAR, track_id INTEGER, dwell_time FLOAT"
    ),
    "line_events": (
        "timestamp TIMESTAMP, camera_id VARCHAR, line_id VARCHAR, "
        "direction VARCHAR, track_id INTEGER"
    ),
    "object_tracks": (
        "timestamp TIMESTAMP, camera_id VARCHAR, track_id INTEGER, "
        "class_id INTEGER, x FLOAT, y FLOAT"
    ),
}


class Telemetry:
    def __init__(self, path: Path | str):
        self._conn = duckdb.connect(str(path))
        for table, columns in TABLES.items():
            self._conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
        self._conn.execute("DROP TABLE IF EXISTS hourly_zone_stats")  # from old versions, unused

    def cursor(self) -> duckdb.DuckDBPyConnection:
        """A connection for one task. DuckDB connections cannot be shared between threads."""
        return self._conn.cursor()

    def query(self, sql: str, params: list | None = None) -> list[tuple]:
        with self.cursor() as cursor:
            return cursor.execute(sql, params or []).fetchall()

    def insert(self, table: str, rows: list[tuple]) -> None:
        """Insert rows as whole columns. Row by row would block a camera for seconds."""
        if not rows:
            return
        columns = [list(column) for column in zip(*rows)]
        values = ", ".join(f"unnest(${i + 1})" for i in range(len(columns)))
        with self.cursor() as cursor:
            cursor.execute(f"INSERT INTO {table} SELECT {values}", columns)

    def close(self) -> None:
        self._conn.close()


class TelemetryBuffer:
    """Collects the events of one camera until they are written."""

    def __init__(self, camera_id: str):
        self.camera_id = camera_id
        self._rows: dict[str, list[tuple]] = {table: [] for table in TABLES}

    def add(self, result: FrameResult) -> None:
        for e in result.zone_events:
            self._add("zone_events", e, "zone_id", "event_type", "track_id", "dwell_time")
        for e in result.line_events:
            self._add("line_events", e, "line_id", "direction", "track_id")
        for e in result.track_events:
            self._add("object_tracks", e, "track_id", "class_id", "x", "y")

    def _add(self, table: str, event: dict, *keys: str) -> None:
        time = datetime.fromtimestamp(event["timestamp"])
        self._rows[table].append((time, self.camera_id, *(event[k] for k in keys)))

    def flush(self) -> None:
        rows, self._rows = self._rows, {table: [] for table in TABLES}
        for table in TABLES:
            telemetry.insert(table, rows[table])


telemetry = Telemetry(settings.telemetry_path)
