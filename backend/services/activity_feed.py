"""Turns analysis results into the messages of the activity feed, and keeps them in SQLite."""

from collections import deque

from database import connect
from services.analytics_engine import FrameResult

MAX_EVENTS = 200
MIN_DWELL = 1.0  # shorter zone visits are not shown when the object leaves


def _duration(seconds: float) -> str:
    return f"{seconds:.0f}s" if seconds < 60 else f"{seconds / 60:.1f}m"


class ActivityFeed:
    """The newest events of one camera."""

    def __init__(self, camera_id: str, has_zones: bool = False):
        self.camera_id = camera_id
        self._has_zones = has_zones
        self.events: deque[dict] = deque(maxlen=MAX_EVENTS)
        self._unsaved: list[dict] = []
        self._newest_id = 0  # track IDs only go up
        self._load()

    def add(self, result: FrameResult, now: float) -> list[dict]:
        """Returns the new events of this frame."""
        new = []
        if not self._has_zones:
            for box in result.boxes:
                if box["id"] > self._newest_id:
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
            kind, way = (
                ("wrong_way", f"wrong way, {way}") if e["wrong_way"] else ("line_cross", way)
            )
            message = f"{e['label']} crossed {e['zone']} ({way})"
            new.append(self._event(kind, message, e["zone"], now))

        for i, event in enumerate(new):
            event["timestamp"] += i / 1e6  # the page takes two equal events for one
        self.events.extend(new)
        self._unsaved.extend(new)
        return new

    def add_event(self, kind: str, message: str, zone: str | None, now: float) -> dict:
        event = self._event(kind, message, zone, now)
        self.events.append(event)
        self._unsaved.append(event)
        return event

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
        with connect() as conn:
            conn.executemany(
                "INSERT INTO livestream_events (camera_id, type, message, zone, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                rows,
            )
        self._unsaved.clear()

    def _load(self) -> None:
        with connect() as conn:
            rows = conn.execute(
                "SELECT type, message, zone, timestamp FROM livestream_events "
                "WHERE camera_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?",
                (self.camera_id, MAX_EVENTS),
            ).fetchall()
        self.events.extend(reversed(rows))
