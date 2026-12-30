"""Live cameras: capture, analysis, and delivery to the browsers that watch."""

import asyncio
import logging
import threading
import time
from collections.abc import AsyncIterator

import cv2
import numpy as np

from services.activity_feed import ActivityFeed
from services.analytics_engine import AnalyticsEngine
from services.history import CameraHistory
from services.metrics_collector import metrics_collector
from services.video_capture import open_capture

logger = logging.getLogger(__name__)

RETRY_SECONDS = 5
SAVE_SECONDS = 30  # rarely, to spare the SD card
UPDATE_SECONDS = 0.5
MAX_PICTURE_WIDTH = 1280


def encode_jpeg(frame: np.ndarray) -> bytes:
    h, w = frame.shape[:2]
    if w > MAX_PICTURE_WIDTH:
        size = (MAX_PICTURE_WIDTH, h * MAX_PICTURE_WIDTH // w)
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def _message_frame(text: str) -> bytes:
    """A picture with a text, shown when there is no camera picture."""
    frame = np.full((360, 640, 3), 40, dtype=np.uint8)
    (width, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
    position = (max(10, (640 - width) // 2), 185)
    cv2.putText(
        frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA
    )
    return encode_jpeg(frame)


class Broadcast:
    """Sends items from the camera thread to any number of requests."""

    def __init__(self, queue_size: int):
        self._queue_size = queue_size
        self._clients: dict[asyncio.Queue, asyncio.AbstractEventLoop] = {}

    def __bool__(self) -> bool:
        return bool(self._clients)

    def send(self, item) -> None:
        for queue, loop in list(self._clients.items()):
            try:
                loop.call_soon_threadsafe(self._put, queue, item)
            except RuntimeError:
                pass  # the server is shutting down

    @staticmethod
    def _put(queue: asyncio.Queue, item) -> None:
        if queue.full():
            queue.get_nowait()  # a slow client skips old items
        queue.put_nowait(item)

    def close(self) -> None:
        """End all listeners."""
        self.send(None)

    async def listen(self) -> AsyncIterator:
        queue: asyncio.Queue = asyncio.Queue(self._queue_size)
        self._clients[queue] = asyncio.get_running_loop()
        try:
            while (item := await queue.get()) is not None:
                yield item
        finally:
            self._clients.pop(queue, None)


class LiveStream:
    """One camera, analysed in its own thread until it is stopped."""

    def __init__(self, camera: dict):
        """`camera` is a row of the cameras table."""
        self.id: str = camera["id"]
        self.source: str = str(camera["device_id"] or camera["url"] or "")
        self.fps: int = camera["fps"]
        self._engine_options = {
            "model_name": camera["model_name"],
            "zones": camera["zones"],
            "classes": camera["classes"],
            "confidence": camera["confidence_threshold"],
        }
        self.started_at = time.time()
        self.video = Broadcast(queue_size=2)
        self.events = Broadcast(queue_size=100)
        self.last_picture: bytes | None = None
        self.feed = ActivityFeed(self.id)
        self._history = CameraHistory(self.id)
        self.stats = metrics_collector.add_camera(self.id, camera["name"])
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f"camera-{self.id}", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5)
        self.video.close()
        self.events.close()
        metrics_collector.remove_camera(self.id)

    # ── Camera thread ────────────────────────────────────────────

    def _run(self) -> None:
        self._show_message("Connecting...")
        engine = None
        while not self._stop.is_set():
            try:
                engine = engine or AnalyticsEngine(**self._engine_options)
                message = self._watch(engine)
            except (FileNotFoundError, ValueError) as e:
                message = str(e)  # the model is missing or not usable
            except Exception as e:
                logger.exception("Camera %s failed", self.id)
                message = f"Error: {e}"
            if not self._stop.is_set():
                logger.warning("Camera %s: %s Next try in %d s", self.id, message, RETRY_SECONDS)
                self._show_message(message)
                self._stop.wait(RETRY_SECONDS)
        if engine:
            self._publish(engine.finish(), time.time())
        self._save()

    def _watch(self, engine: AnalyticsEngine) -> str:
        """Analyse the camera until it stops. Returns the reason."""
        capture = open_capture(self.source)
        seen_picture = False
        next_save = time.monotonic() + SAVE_SECONDS
        next_update = 0.0
        try:
            while not self._stop.is_set():
                started = time.monotonic()
                ok, frame = capture.read()
                if not ok:
                    return "Connection lost." if seen_picture else "No signal from the camera."
                seen_picture = True

                now = time.time()
                result = engine.process_frame(frame, now)
                self.stats.add_frame()
                self._publish(result, now)
                if self.video:
                    engine.draw_annotations(frame, result)
                    self._show(encode_jpeg(frame))
                if self.events and started >= next_update:
                    next_update = started + UPDATE_SECONDS
                    self.events.send(self._update(result, now))
                if started >= next_save:
                    next_save = started + SAVE_SECONDS
                    self._save()
                self._stop.wait(max(0.0, started + 1 / self.fps - time.monotonic()))
        finally:
            capture.release()
        return "Stopped."

    def _publish(self, result, now: float) -> None:
        self._history.add(result)
        for event in self.feed.add(result, now):
            self.events.send(event)

    @staticmethod
    def _update(result, now: float) -> dict:
        """Counts and object positions for the live page."""
        return {
            "type": "zone_update",
            "zone_counts": result.zone_counts,
            "total_count": result.total_count,
            "points": [{"x": e["x"], "y": e["y"]} for e in result.track_events],
            "timestamp": now,
        }

    def _save(self) -> None:
        try:
            self._history.save()
            self.feed.save()
        except Exception:
            logger.exception("Could not save the events of camera %s", self.id)

    def _show(self, picture: bytes) -> None:
        self.last_picture = picture
        self.video.send(picture)

    def _show_message(self, text: str) -> None:
        self._show(_message_frame(text))


class LivestreamManager:
    def __init__(self):
        self._streams: dict[str, LiveStream] = {}
        self._lock = threading.Lock()

    def get(self, camera_id: str) -> LiveStream | None:
        return self._streams.get(camera_id)

    def get_or_start(self, camera: dict) -> LiveStream:
        with self._lock:
            stream = self._streams.get(camera["id"])
            if stream is None:
                stream = self._streams[camera["id"]] = LiveStream(camera)
                stream.start()
            stream.stats.name = camera["name"]  # it can change while the camera runs
            return stream

    def stop(self, camera_id: str) -> None:
        with self._lock:
            stream = self._streams.pop(camera_id, None)
        if stream:
            stream.stop()

    def stop_all(self) -> None:
        for camera_id in list(self._streams):
            self.stop(camera_id)


livestream_manager = LivestreamManager()
