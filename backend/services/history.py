"""Saves what the cameras saw: zone visits, line crossings and the heatmap."""

import logging
import time
from collections import Counter, deque

from database import connect
from services.analytics_engine import FrameResult

logger = logging.getLogger(__name__)

RETENTION_DAYS = 90
COLUMNS, ROWS = 64, 36  # of the heatmap
HEATMAP_SECONDS = 1  # one point for each object, so a busy camera does not count more


class CameraHistory:
    """Collects the results of one camera until they are saved."""

    def __init__(self, camera_id: str):
        self.camera_id = camera_id
        # The limit only matters when saving fails for a long time.
        self._visits: deque[tuple] = deque(maxlen=50_000)
        self._heatmap: Counter[tuple[int, int]] = Counter()
        self._next_points = 0.0

    def add(self, result: FrameResult, now: float) -> None:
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

    def save(self) -> None:
        if not self._visits and not self._heatmap:
            return
        with connect() as conn:
            conn.executemany("INSERT INTO visits VALUES (?, ?, ?, ?, ?)", self._visits)
            conn.executemany(
                "INSERT INTO heatmap VALUES (?, ?, ?, ?) "
                "ON CONFLICT DO UPDATE SET count = count + excluded.count",
                [(self.camera_id, hour, cell, n) for (hour, cell), n in self._heatmap.items()],
            )
        self._visits.clear()
        self._heatmap.clear()


def delete_old() -> None:
    oldest = time.time() - RETENTION_DAYS * 86400
    with connect() as conn:
        conn.execute("DELETE FROM visits WHERE time < ?", (oldest,))
        conn.execute("DELETE FROM heatmap WHERE hour < ?", (oldest // 3600,))
        conn.execute("DELETE FROM livestream_events WHERE timestamp < ?", (oldest,))


def delete_camera(conn, camera_id: str) -> None:
    for table in ("visits", "heatmap", "livestream_events"):
        conn.execute(f"DELETE FROM {table} WHERE camera_id = ?", (camera_id,))
