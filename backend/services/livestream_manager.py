"""Live cameras: capture, analysis, and delivery to the pages that watch."""

import logging
import threading
import time
from datetime import UTC, datetime

from services import zone_limits
from services.activity_feed import ActivityFeed
from services.analytics_engine import AnalyticsEngine
from services.history import CameraHistory
from services.metrics_collector import metrics_collector
from services.video_capture import (
    FRAME,
    LiveCapture,
    encode_jpeg,
    open_capture,
    shrink,
    why_no_picture,
)
from services.viewer import Viewer, status_message

logger = logging.getLogger(__name__)

RETRY_SECONDS = 5  # the first tries are faster
SAVE_SECONDS = 30  # rarely, to spare the SD card
UPDATE_SECONDS = 0.5


class LiveStream:
    """One camera, analysed in its own thread until it is stopped."""

    def __init__(self, camera: dict):
        """`camera` is a row of the cameras table."""
        self.id: str = camera["id"]
        self.source: str = str(camera["device_id"] or camera["url"] or "")
        self.fps: int = camera["fps"]
        self.zones: list[dict] = camera["zones"]
        self._engine_options = {
            "model_name": camera["model_name"],
            "zones": self.zones,
            "classes": camera["classes"],
            "confidence": camera["confidence_threshold"],
            "small_objects": camera["small_objects"],
        }
        self._viewers: tuple[Viewer, ...] = ()  # replaced, never changed
        self._viewers_lock = threading.Lock()
        self.status = status_message("connecting")
        self._last_picture = time.time()  # or when it was started
        self._next_save = 0.0
        self.feed = ActivityFeed(self.id)
        self._history = CameraHistory(self.id, self.zones)
        self._update_counts({})
        self._limits = zone_limits.ZoneLimits(self.zones)
        self.stats = metrics_collector.add_camera(self.id, camera["name"])
        self._stop = threading.Event()
        self._capture: LiveCapture | None = None
        self._thread = threading.Thread(target=self._run, name=f"camera-{self.id}", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._capture:  # it can wait long for a camera that hangs
            self._capture.release()
        if self._thread.is_alive():
            self._thread.join(timeout=5)
        for viewer in self._viewers:
            viewer.close()
        metrics_collector.remove_camera(self.id)

    # ── Viewers ──────────────────────────────────────────────────

    def add_viewer(self, viewer: Viewer) -> None:
        with self._viewers_lock:
            self._viewers += (viewer,)
        viewer.send(self.status)
        viewer.send(self.counts)
        viewer.send({"type": "events", "events": list(self.feed.events)})
        if self._stop.is_set():
            viewer.close()

    def remove_viewer(self, viewer: Viewer) -> None:
        with self._viewers_lock:
            self._viewers = tuple(v for v in self._viewers if v is not viewer)

    def _send(self, message: dict) -> None:
        for viewer in self._viewers:
            viewer.send(message)

    def _set_status(self, state: str, message: str = "") -> None:
        if state == "live":
            self._last_picture = time.time()
        since = self._last_picture if state == "offline" else None
        status = status_message(state, message, since)
        if status != self.status:
            if state == "offline":  # nobody knows who is there now
                self.counts = {**self.counts, "now": {}}
            self.status = status
            self._send(status)
            if state == "offline":  # once, a camera can be off for days
                logger.warning("Camera %s: %s", self.stats.name, message)

    def _update_counts(self, now: dict[str, int]) -> None:
        """Counts of today, and how many are in each area now. Empty when nobody knows."""
        self.counts = {"type": "counts", "today": self._history.today(time.time()), "now": now}
        self._send(self.counts)

    # ── Camera thread ────────────────────────────────────────────

    def _run(self) -> None:
        engine = None
        wait = 0.0
        while not self._stop.wait(wait):
            wait = min(RETRY_SECONDS, 2 * wait or 1)
            try:
                self._update_counts({})  # the day can end while it is offline
                engine = engine or AnalyticsEngine(**self._engine_options)
                message = self._watch(engine)
                if self.status["state"] == "live":
                    wait = 1  # it worked until now
            except (FileNotFoundError, ValueError) as e:
                message = str(e)  # the model is missing or not usable
            except Exception:
                logger.exception("Camera %s failed", self.id)
                wait = RETRY_SECONDS
                message = "Unexpected error. The log of the server has more."
            if not self._stop.is_set():
                self._set_status("offline", message)
                self._save_sometimes()
        if engine:
            self._publish(engine.finish(), time.time())
        self._save(last=True)

    def _watch(self, engine: AnalyticsEngine) -> str:
        """Analyse the camera until it stops. Returns the reason."""
        capture = self._capture = open_capture(self.source)
        seen_picture = False
        next_update = next_look = took = 0.0
        try:
            while not self._stop.is_set():
                ok, frame = capture.read()
                started = time.monotonic()
                if self._stop.is_set():
                    break
                if not ok:
                    return "Connection lost." if seen_picture else why_no_picture(self.source)
                seen_picture = True
                self._set_status("live")

                now = time.time()
                # At the set speed, or when this picture is probably done.
                capture.next = max(capture.next + 1 / self.fps, started + took - FRAME)
                if started < next_look - FRAME / 2:  # only for the page
                    result = engine.follow(started)
                else:
                    result = engine.process_frame(frame, now, clock=started)
                    next_look = started + engine.wait
                    self.stats.add_frame()
                    self._publish(result, now)
                waiting = [(v, v.wanted_width) for v in self._viewers if v.wanted_width]
                # Pages in the background do not ask for pictures.
                if not any(v.asked > started - 2 for v in self._viewers):
                    capture.next = max(capture.next, next_look)
                if waiting:
                    boxes = self._boxes(result, frame)
                    widths = {width for _, width in waiting}
                    pictures = {w: encode_jpeg(shrink(frame, w)) for w in widths}
                    for viewer, width in waiting:
                        viewer.send_picture(pictures[width], boxes)
                if started >= next_update:
                    next_update = started + UPDATE_SECONDS
                    self._update_counts(result.zone_now)
                    for change in self._limits.check(result.zone_now, started):
                        self._tell(change, now)
                self._save_sometimes()
                took = time.monotonic() - started
        finally:
            capture.release()
        return "Stopped."

    @staticmethod
    def _boxes(result, frame) -> dict:
        """What the page draws on this picture. Positions are 0 to 1."""
        h, w = frame.shape[:2]
        return {
            "type": "boxes",
            "boxes": [
                {
                    "id": box["id"],
                    "label": box["label"],
                    "x": round(box["x"] / w, 4),
                    "y": round(box["y"] / h, 4),
                    "w": round(box["w"] / w, 4),
                    "h": round(box["h"] / h, 4),
                    "state": "inside"
                    if box["in_zone"]
                    else "counted"
                    if box["is_counted"]
                    else "seen",
                    "seconds": int(box["dwell_time"]),
                }
                for box in result.boxes
            ],
        }

    def _publish(self, result, now: float) -> None:
        self._history.add(result, now)
        events = self.feed.add(result, now)
        if events:
            self._send({"type": "events", "events": events})

    def _tell(self, change: dict, now: float) -> None:
        """A zone went over its limit, or came back."""
        kind = "over_limit" if change["over"] else "within_limit"
        event = self.feed.add_event(kind, change["text"], change["zone"], now)
        self._send({"type": "events", "events": [event]})
        zone_limits.send(
            {
                "camera_id": self.id,
                "camera": self.stats.name,
                **change,
                "text": f"{self.stats.name}: {change['text']}",
                "time": datetime.fromtimestamp(now, UTC).isoformat(timespec="seconds"),
            }
        )

    def _save_sometimes(self) -> None:
        now = time.monotonic()
        if now >= self._next_save:
            self._next_save = now + SAVE_SECONDS
            self._save()

    def _save(self, last: bool = False) -> None:
        try:
            self._history.save(last)
            self.feed.save()
        except Exception:
            logger.exception("Could not save the events of camera %s", self.id)


class LivestreamManager:
    def __init__(self):
        self._streams: dict[str, LiveStream] = {}
        self._lock = threading.Lock()

    def get(self, camera_id: str) -> LiveStream | None:
        return self._streams.get(camera_id)

    def all(self) -> list[LiveStream]:
        return list(self._streams.values())

    def get_or_start(self, camera: dict) -> LiveStream:
        with self._lock:
            stream = self._streams.get(camera["id"])
            if stream is None:
                stream = self._streams[camera["id"]] = LiveStream(camera)
                stream.start()
            stream.stats.name = camera["name"]  # it can change while the camera runs
            return stream

    def disconnect_viewers(self) -> None:
        """After a session ended. Open pages connect again if they still may."""
        for stream in self.all():
            for viewer in stream._viewers:
                viewer.close()

    def stop(self, camera_id: str) -> None:
        with self._lock:
            stream = self._streams.pop(camera_id, None)
        if stream:
            stream.stop()

    def stop_all(self) -> None:
        for camera_id in list(self._streams):
            self.stop(camera_id)


livestream_manager = LivestreamManager()
