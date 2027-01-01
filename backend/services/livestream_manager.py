"""Live cameras: capture, analysis, and delivery to the pages that watch."""

import logging
import threading
import time
from collections import deque
from datetime import UTC, datetime

from services import zone_limits
from services.activity_feed import ActivityFeed
from services.analytics_engine import AnalyticsEngine, FrameResult
from services.history import CameraHistory
from services.metrics_collector import metrics_collector
from services.video_capture import (
    FRAME,
    STALL_SECONDS,
    LiveCapture,
    encode_jpeg,
    open_capture,
    shrink,
    why_no_picture,
)
from services.viewer import Viewer, status_message

logger = logging.getLogger(__name__)

RETRY_SECONDS = 5  # the first tries are faster
OFFLINE_SECONDS = 60  # before it is an alert, a camera can start again
SAVE_SECONDS = 30  # rarely, to spare the SD card
UPDATE_SECONDS = 0.5
PICTURE_DELAY = 0.2  # seconds, and more for each other camera, as the model needs longer
MORE_DELAY = 0.05
TOO_FAST = (
    "Objects move too fast for this camera, so some are not counted. "
    "Give it more frames per second, or use fewer cameras."
)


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
        self._last_seen = time.monotonic()
        self._next_save = 0.0
        self.feed = ActivityFeed(self.id)
        # Also from before a restart or a change of the camera
        states = [e["type"] for e in self.feed.events if e["type"] in ("offline", "online")]
        self._told_offline = states[-1:] == ["offline"]
        self._history = CameraHistory(self.id, self.zones)
        self._update_counts({})
        self._limits = zone_limits.ZoneLimits(self.zones)
        self.stats = metrics_collector.add_camera(self.id, camera["name"])
        self._stop = threading.Event()
        self._capture: LiveCapture | None = None
        # The capture and its last results for the pages. None without a picture.
        self._live: tuple[LiveCapture, tuple[FrameResult, ...]] | None = None
        self._picture_wanted = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f"camera-{self.id}", daemon=True)
        self._pictures: threading.Thread | None = None  # only while somebody watches

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._picture_wanted.set()
        if self._capture:  # it can wait long for a camera that hangs
            self._capture.release()
        if self._thread.is_alive():
            self._thread.join(timeout=5)
        with self._viewers_lock:
            pictures = self._pictures
        if pictures:
            pictures.join(timeout=5)
        for viewer in self._viewers:
            viewer.close()
        metrics_collector.remove_camera(self.id)

    # ── Viewers ──────────────────────────────────────────────────

    def add_viewer(self, viewer: Viewer) -> None:
        with self._viewers_lock:
            self._viewers += (viewer,)
            running = self._pictures and self._pictures.is_alive()
            if not running and not self._stop.is_set():
                self._pictures = threading.Thread(target=self._show, daemon=True)
                self._pictures.start()
        viewer.on_ask = self._picture_wanted.set
        viewer.send(self.status)
        viewer.send(self.counts)
        viewer.send({"type": "events", "events": list(self.feed.events)})
        if self._stop.is_set():
            viewer.close()

    def remove_viewer(self, viewer: Viewer) -> None:
        with self._viewers_lock:
            self._viewers = tuple(v for v in self._viewers if v is not viewer)
        self._picture_wanted.set()  # the thread ends after the last one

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
                self._tell_offline(message)
                self._save_sometimes()
        if engine:
            self._publish(engine.finish(), time.time())
        self._save(last=True)

    def _watch(self, engine: AnalyticsEngine) -> str:
        """Analyse the camera until it stops. Returns the reason."""
        capture = self._capture = open_capture(self.source)
        next_look = next_update = took = 0.0
        try:
            while not self._stop.is_set():
                ok, frame = capture.read()
                started = time.monotonic()
                if self._stop.is_set():
                    break
                if not ok:
                    return "Connection lost." if self._live else why_no_picture(self.source)
                self._set_status("live", TOO_FAST if engine.tracker.too_fast else "")
                self._last_seen = started
                if self._told_offline:
                    self._told_offline = False
                    self._tell("online", {"offline": False, "text": "Online again"}, time.time())
                if started < next_look - FRAME / 2:
                    continue  # it was read before the last look was done

                now = time.time()
                # At the set speed, or when this picture is probably done.
                capture.next = max(capture.next + 1 / self.fps, started + took - FRAME)
                result = engine.process_frame(frame, now, clock=capture.taken)
                next_look = capture.next = max(capture.next, started + engine.wait)
                if self._live:
                    self._live = capture, (*self._live[1][-5:], result)
                else:  # a page can wait for this since it was opened
                    self._live = capture, (result,)
                    self._picture_wanted.set()
                self.stats.add_frame()
                self._publish(result, now)
                if started >= next_update:
                    next_update = started + UPDATE_SECONDS
                    self._update_counts(result.zone_now)
                    for change in self._limits.check(result.zone_now, started):
                        self._tell("over_limit" if change["over"] else "within_limit", change, now)
                self._save_sometimes()
                took = time.monotonic() - started
        finally:
            capture.release()
            self._live = None
        return "Stopped."

    def _show(self) -> None:
        """
        Send pictures to the pages that ask, in a thread of its own, so they do not wait
        for the model. They are a little late, so it has seen what the boxes have to show.
        With more cameras they take fewer frames of their own, to leave the time to the model.
        """
        next_picture = 0.0
        pending: deque[tuple[float, tuple, dict]] = deque()  # taken, shape, JPEG by width
        while True:
            now = time.monotonic()
            widths = {v.width for v in self._viewers if v.waiting or v.asked > now - 1}
            if not (live := self._live) or not widths or self._stop.is_set():
                pending.clear()
                self._picture_wanted.wait()
                self._picture_wanted.clear()
                with self._viewers_lock:
                    if not self._viewers or self._stop.is_set():
                        self._pictures = None
                        return
                continue

            others = sum(s._live is not None for s in livestream_manager.all() if s is not self)
            last = next_picture + others / self.fps
            delay = PICTURE_DELAY + MORE_DELAY * others
            due = pending[0][0] + delay if pending else now + STALL_SECONDS
            if picture := live[0].picture(next_picture, last, due):
                frame, taken = picture
                next_picture = max(next_picture, taken - FRAME) + 1 / self.fps
                jpegs = {width: encode_jpeg(shrink(frame, width)) for width in widths}
                pending.append((taken, frame.shape, jpegs))
            elif time.monotonic() < due:
                self._stop.wait(0.1)  # the camera is gone
            while pending and pending[0][0] + delay <= time.monotonic():
                self._send_picture(*pending.popleft())

    def _send_picture(self, taken: float, shape: tuple, jpegs: dict[int, bytes]) -> None:
        if not (live := self._live):
            return
        nearest = min(live[1], key=lambda result: abs(result.clock - taken))
        boxes = self._boxes(nearest.at(taken), shape)
        for viewer in self._viewers:
            if viewer.waiting and (jpeg := jpegs.get(viewer.width)):
                viewer.send_picture(jpeg, boxes)

    @staticmethod
    def _boxes(result: FrameResult, shape: tuple) -> dict:
        """What the page draws on this picture. Positions are 0 to 1."""
        h, w = shape[:2]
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

    def _tell_offline(self, reason: str) -> None:
        if not self._told_offline and time.monotonic() - self._last_seen >= OFFLINE_SECONDS:
            self._told_offline = True
            self._tell("offline", {"offline": True, "text": f"Offline. {reason}"}, time.time())

    def _tell(self, kind: str, change: dict, now: float) -> None:
        """Something that people want to know when no page is open."""
        event = self.feed.add_event(kind, change["text"], change.get("zone"), now)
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
