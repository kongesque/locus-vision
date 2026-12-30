"""DuckDB store for camera events: zone visits, line crossings and object positions."""

import logging
from datetime import datetime
from pathlib import Path

import duckdb

from config import settings
from services.analytics_engine import FrameResult

logger = logging.getLogger(__name__)

POSITION_SECONDS = 2  # how often the position of an object is saved, for the heatmap
LIMITS = {"memory_limit": "512MB", "threads": 2}  # leave room on a Raspberry Pi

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


def _open(path: Path) -> duckdb.DuckDBPyConnection:
    try:
        return duckdb.connect(str(path), config=LIMITS)
    except duckdb.Error as e:
        if "lock" in str(e):  # another copy of the app is running
            raise
        # Counting goes on with a new file after a damage, such as from a power cut.
        broken = path.with_name(f"{path.stem}-broken-{datetime.now():%Y%m%d-%H%M%S}")
        logger.error("Cannot open %s, moved it to %s: %s", path, broken, e)
        path.rename(broken.with_suffix(".duckdb"))
        wal = path.with_name(path.name + ".wal")
        if wal.exists():
            wal.rename(broken.with_suffix(".duckdb.wal"))
        return duckdb.connect(str(path), config=LIMITS)


class Telemetry:
    def __init__(self, path: Path):
        self._conn = _open(path)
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
        self._position_saved: dict[int, float] = {}  # track -> time

    def add(self, result: FrameResult) -> None:
        for e in result.zone_events:
            self._add("zone_events", e, "zone_id", "event_type", "track_id", "dwell_time")
        for e in result.line_events:
            self._add("line_events", e, "line_id", "direction", "track_id")
        for e in result.track_events:
            if e["timestamp"] - self._position_saved.get(e["track_id"], 0.0) >= POSITION_SECONDS:
                self._position_saved[e["track_id"]] = e["timestamp"]
                self._add("object_tracks", e, "track_id", "class_id", "x", "y")

    def _add(self, table: str, event: dict, *keys: str) -> None:
        time = datetime.fromtimestamp(event["timestamp"])
        self._rows[table].append((time, self.camera_id, *(event[k] for k in keys)))

    def flush(self) -> None:
        rows, self._rows = self._rows, {table: [] for table in TABLES}
        newest = max(self._position_saved.values(), default=0.0)
        self._position_saved = {
            track: saved
            for track, saved in self._position_saved.items()
            if newest - saved < POSITION_SECONDS
        }
        for table in TABLES:
            telemetry.insert(table, rows[table])


telemetry = Telemetry(settings.telemetry_path)
