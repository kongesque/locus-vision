"""Turns analysis results into the messages of the activity feed, and keeps them in SQLite."""

import sqlite3
from collections import deque
from contextlib import closing

from config import settings
from services.analytics_engine import FrameResult

MAX_EVENTS = 200
MIN_DWELL = 1.0  # shorter zone visits are not shown when the object leaves


def _duration(seconds: float) -> str:
    return f"{seconds:.0f}s" if seconds < 60 else f"{seconds / 60:.1f}m"


class ActivityFeed:
    """The newest events of one camera."""

    def __init__(self, camera_id: str):
        self.camera_id = camera_id
        self.events: deque[dict] = deque(maxlen=MAX_EVENTS)
        self._unsaved: list[dict] = []
        self._newest_id = 0  # track IDs only go up
        self._load()

    def add(self, result: FrameResult, now: float) -> list[dict]:
        """Returns the new events of this frame."""
        new = []
        entered = {e["track_id"] for e in result.zone_events if e["event_type"] == "enter"}
        for box in result.boxes:
            if box["id"] > self._newest_id and box["id"] not in entered:
                label = box["label"]
                new.append(self._event(label.lower(), f"{label} entered the view", None, now))
        self._newest_id = max([self._newest_id, *(box["id"] for box in result.boxes)])

        for e in result.zone_events:
            if e["event_type"] == "enter":
                new.append(self._event("zone", f"{e['label']} entered {e['zone']}", e["zone"], now))
            elif e["dwell_time"] >= MIN_DWELL:
                message = f"{e['label']} left {e['zone']} after {_duration(e['dwell_time'])}"
                new.append(self._event("zone_exit", message, e["zone"], now))
        for e in result.line_events:
            way = "A → B" if e["direction"] == "in" else "B → A"
            new.append(
                self._event(
                    "line_cross", f"{e['label']} crossed {e['zone']} ({way})", e["zone"], now
                )
            )
        for alert in result.alerts:
            new.append(self._event(alert["type"], alert["message"], alert["zone"], now))

        self.events.extend(new)
        self._unsaved.extend(new)
        return new

    @staticmethod
    def _event(kind: str, message: str, zone: str | None, now: float) -> dict:
        message = message[:1].upper() + message[1:]
        return {"type": kind, "message": message, "zone": zone, "timestamp": now}

    def save(self) -> None:
        if not self._unsaved:
            return
        rows = [
            (self.camera_id, e["type"], e["message"], e["zone"], e["timestamp"])
            for e in self._unsaved
        ]
        with closing(sqlite3.connect(settings.database_path)) as conn, conn:
            conn.executemany(
                "INSERT INTO livestream_events (camera_id, type, message, zone, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                rows,
            )
        self._unsaved.clear()

    def _load(self) -> None:
        with closing(sqlite3.connect(settings.database_path)) as conn:
            rows = conn.execute(
                "SELECT type, message, zone, timestamp FROM livestream_events "
                "WHERE camera_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?",
                (self.camera_id, MAX_EVENTS),
            ).fetchall()
        for row in reversed(rows):
            self.events.append(dict(zip(("type", "message", "zone", "timestamp"), row)))
