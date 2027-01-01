"""Saves what the cameras saw: zone visits, line crossings, the heatmap and when they watched."""

import logging
import time
from collections import Counter, deque
from datetime import date, datetime, timedelta

from database import connect
from services.activity_feed import MAX_EVENTS
from services.analytics_engine import FrameResult
from services.counts import add_counts, count_name, no_counts

logger = logging.getLogger(__name__)

TABLES = ("visits", "heatmap", "watched", "livestream_events", "checks")
RETENTION_DAYS = 90
COLUMNS, ROWS = 64, 36  # of the heatmap
HEATMAP_SECONDS = 1  # one point for each object, so a busy camera does not count more
QUARTER = 900  # seconds, the smallest step between time zones
MAX_GAP_SECONDS = 5  # between two looks, a camera that is on has one every 2 seconds
SAVE_WATCHED_SECONDS = 300  # rarely, an empty street should not wear out the SD card


class CameraHistory:
    """Collects the results of one camera until they are saved."""

    def __init__(self, camera_id: str, zones: list[dict]):
        self.camera_id = camera_id
        self._zones = zones
        self._day = (0.0, 0.0)  # start and end
        self._today: dict[str, int] = {}
        # The limit only matters when saving fails for a long time.
        self._visits: deque[tuple] = deque(maxlen=50_000)
        self._heatmap: Counter[tuple[int, int]] = Counter()
        self._next_points = 0.0
        self._watched: Counter[int] = Counter()
        self._last_look = 0.0
        self._save_watched_at = 0.0

    def today(self, now: float) -> dict[str, int]:
        """The counts of this day, also from before the camera was started again."""
        if not self._day[0] <= now < self._day[1]:
            day = date.fromtimestamp(now)
            start, end = (
                datetime.combine(d, datetime.min.time()).timestamp()
                for d in (day, day + timedelta(days=1))
            )
            with connect() as conn:
                rows = conn.execute(
                    "SELECT zone_id, direction, count(*) AS count FROM visits "
                    "WHERE time >= ? AND time < ? AND camera_id = ? GROUP BY zone_id, direction",
                    (start, end, self.camera_id),
                ).fetchall()
            saved = {count_name(r["zone_id"], r["direction"]): r["count"] for r in rows}
            self._today = {name: saved.get(name, 0) for name in no_counts(self._zones)}
            self._day = (start, end)
        return dict(self._today)

    def add(self, result: FrameResult, now: float) -> None:
        if result.zone_events or result.line_events:
            self.today(now)  # on a new day it starts again
            add_counts(self._today, result)
        if 0 < now - self._last_look <= MAX_GAP_SECONDS:
            self._watched[int(now // QUARTER)] += now - self._last_look
        self._last_look = now
        for e in result.zone_events:
            if e["event_type"] == "exit":
                came = e["timestamp"] - e["dwell_time"]
                self._visits.append((self.camera_id, e["zone_id"], came, e["dwell_time"], None))
        for e in result.line_events:
            self._visits.append(
                (self.camera_id, e["line_id"], e["timestamp"], None, e["direction"])
            )
        if self._next_points - HEATMAP_SECONDS <= now < self._next_points:
            return
        self._next_points = now + HEATMAP_SECONDS
        for x, y in result.positions:
            column = min(max(int(x * COLUMNS), 0), COLUMNS - 1)
            row = min(max(int(y * ROWS), 0), ROWS - 1)
            self._heatmap[int(now // 3600), row * COLUMNS + column] += 1

    def save(self, last: bool = False) -> None:
        now = time.monotonic()
        nobody_came = not self._visits and not self._heatmap
        if nobody_came and (not self._watched or (now < self._save_watched_at and not last)):
            return
        with connect() as conn:
            conn.executemany("INSERT INTO visits VALUES (?, ?, ?, ?, ?)", self._visits)
            conn.executemany(
                "INSERT INTO heatmap VALUES (?, ?, ?, ?) "
                "ON CONFLICT DO UPDATE SET count = count + excluded.count",
                [(self.camera_id, hour, cell, n) for (hour, cell), n in self._heatmap.items()],
            )
            conn.executemany(
                "INSERT INTO watched VALUES (?, ?, ?) "
                "ON CONFLICT DO UPDATE SET seconds = seconds + excluded.seconds",
                [(self.camera_id, *item) for item in self._watched.items()],
            )
        self._visits.clear()
        self._heatmap.clear()
        self._watched.clear()
        self._save_watched_at = now + SAVE_WATCHED_SECONDS


def delete_old() -> None:
    oldest = time.time() - RETENTION_DAYS * 86400
    with connect() as conn:
        conn.execute("DELETE FROM visits WHERE time < ?", (oldest,))
        conn.execute("DELETE FROM heatmap WHERE hour < ?", (oldest // 3600,))
        conn.execute("DELETE FROM watched WHERE quarter < ?", (oldest // QUARTER,))
        # Pages only show the newest messages of a camera.
        conn.execute(
            """DELETE FROM livestream_events WHERE id IN (SELECT id FROM (
                   SELECT id, row_number() OVER (PARTITION BY camera_id ORDER BY id DESC) AS place
                   FROM livestream_events) WHERE place > ?)""",
            (MAX_EVENTS,),
        )


def delete_camera(conn, camera_id: str) -> None:
    for table in TABLES:
        conn.execute(f"DELETE FROM {table} WHERE camera_id = ?", (camera_id,))
