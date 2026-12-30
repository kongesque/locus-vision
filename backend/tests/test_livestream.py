"""Cameras and live streams, with a small HTTP camera on this computer."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np
import pytest

from services.activity_feed import ActivityFeed
from services.analytics_engine import FrameResult
from services.livestream_manager import _message_frame, livestream_manager
from services.telemetry import telemetry
from services.video_capture import open_capture

SQUARE = [{"x": x, "y": y} for x, y in ((0.2, 0), (0.8, 0), (0.8, 1), (0.2, 1))]


class HttpCamera(BaseHTTPRequestHandler):
    """An MJPEG camera with a moving box."""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        try:
            for i in range(10_000):
                frame = np.zeros((120, 160, 3), dtype=np.uint8)
                cv2.rectangle(frame, (i * 5 % 120, 30), (i * 5 % 120 + 40, 90), (255, 255, 255), -1)
                picture = cv2.imencode(".jpg", frame)[1].tobytes()
                head = (
                    f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(picture)}\r\n\r\n"
                )
                self.wfile.write(head.encode() + picture + b"\r\n")
                time.sleep(0.03)
        except OSError:
            pass  # the client is gone

    def log_message(self, *args):
        pass


@pytest.fixture
def camera_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), HttpCamera)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/video"
    server.shutdown()


@pytest.fixture
def camera(api, camera_url, fake_model):
    zones = json.dumps([{"id": "z", "name": "Door", "points": SQUARE}])
    body = {
        "id": "cam",
        "name": "Gate",
        "url": camera_url,
        "model_name": fake_model,
        "zones": zones,
    }
    assert api.post("/api/cameras", json=body).status_code == 200
    yield "cam"
    livestream_manager.stop_all()


def wait_until(check, seconds: float = 10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.05)
    raise TimeoutError


def start(api, camera_id: str):
    """Start the stream like a viewer does. The test client cannot stop an endless response."""
    row = {**api.get(f"/api/cameras/{camera_id}").json()}
    return livestream_manager.get_or_start(row)


def test_capture():
    with pytest.raises(ValueError):
        open_capture("/etc/passwd")
    with pytest.raises(ValueError):
        open_capture("")
    started = time.monotonic()
    assert open_capture("http://127.0.0.1:9/none").read() == (False, None)
    assert time.monotonic() - started < 5


def test_capture_gives_the_newest_frame(camera_url):
    capture = open_capture(camera_url)
    ok, frame = capture.read()
    assert ok and frame.shape == (120, 160, 3)
    time.sleep(0.5)
    started = time.monotonic()
    assert capture.read()[0] and capture.read()[0]
    assert time.monotonic() - started < 1
    capture.release()


def test_live_camera(api, camera):
    assert api.get("/api/livestream/cam/status").json()["is_active"] is False
    stream = start(api, camera)
    wait_until(lambda: stream.stats.total_frames > 5)

    status = api.get("/api/livestream/cam/status").json()
    assert status["is_active"] and status["fps"] > 0
    (stats,) = api.get("/api/system/stats").json()["cameras"]
    assert (stats["id"], stats["name"]) == ("cam", "Gate")
    metrics = api.get("/api/metrics").text
    assert 'locusvision_camera_fps{camera="cam"}' in metrics
    assert "locusvision_active_cameras 1" in metrics

    livestream_manager.stop("cam")
    assert not stream._thread.is_alive()
    kinds = telemetry.query("SELECT event_type FROM zone_events WHERE camera_id = 'cam'")
    assert kinds == [("enter",), ("exit",)]
    # The feed is still there when the stream is not running.
    events = api.get("/api/livestream/cam/recent-events").json()["events"]
    assert events[-1]["message"] == "Car entered Door"


async def test_viewers_get_pictures_and_events(api, camera):
    stream = start(api, camera)
    pictures, events = stream.video.listen(), stream.events.listen()
    for _ in range(3):
        assert (await anext(pictures)).startswith(b"\xff\xd8")
    found = [await anext(events) for _ in range(3)]
    update = next(e for e in found if e["type"] == "zone_update")
    assert update["zone_counts"].keys() == {"z"}
    await pictures.aclose()
    assert not stream.video
    stream.events.close()
    assert [e async for e in events][-1:] != [None]
    await events.aclose()


def test_unreachable_camera_shows_a_message(api, fake_model):
    body = {"id": "gone", "name": "Gone", "url": "http://127.0.0.1:9/x", "model_name": fake_model}
    api.post("/api/cameras", json=body)
    stream = start(api, "gone")
    message = _message_frame("No signal from the camera.")
    wait_until(lambda: stream.last_picture == message)
    started = time.monotonic()
    livestream_manager.stop("gone")
    assert time.monotonic() - started < 2


def test_unknown_camera(api):
    for path in ("video", "events"):
        assert api.get(f"/api/livestream/none/{path}").status_code == 404


def test_camera_crud(api, camera):
    assert api.post("/api/cameras", json={"id": "cam", "name": "Again"}).status_code == 409
    stream = start(api, camera)
    assert (
        api.put("/api/cameras/cam", json={"name": "Yard", "status": "active"}).json()["name"]
        == "Yard"
    )
    assert livestream_manager.get("cam") is stream
    changed = api.put("/api/cameras/cam", json={"confidence_threshold": 0.4}).json()
    assert changed["confidence_threshold"] == 0.4
    assert livestream_manager.get("cam") not in (stream, None)  # started again

    assert [c["id"] for c in api.get("/api/cameras").json()] == ["cam"]
    assert api.delete("/api/cameras/cam").status_code == 200
    for method in ("GET", "PUT", "DELETE"):
        assert api.request(method, "/api/cameras/cam", json={}).status_code == 404
    assert api.get("/api/livestream/cam/recent-events").json() == {"events": []}


def test_active_cameras_start_with_the_app(api, camera):
    with api:
        assert livestream_manager.get("cam") is None  # still a draft
        api.put("/api/cameras/cam", json={"status": "active"})
        assert livestream_manager.get("cam")
    assert livestream_manager.get("cam") is None
    with api:
        wait_until(lambda: livestream_manager.get("cam").stats.total_frames > 2)


def test_new_camera_keeps_its_threshold(api):
    body = {"name": "Cam", "url": "rtsp://x", "confidence_threshold": 0.6}
    camera = api.post("/api/cameras", json=body).json()
    assert (camera["confidence_threshold"], camera["model_name"]) == (0.6, "yolo11n-int8")


def test_preview_needs_a_camera_address(api):
    assert api.get("/api/cameras/preview", params={"source": "/etc/passwd"}).status_code == 400
    assert api.get("/api/cameras/none/preview-stream").status_code == 404
    # A camera that cannot be reached ends the response.
    res = api.get("/api/cameras/preview", params={"source": "http://127.0.0.1:9/x"})
    assert res.status_code == 200 and res.content == b""


def test_feed_messages():
    feed = ActivityFeed("cam")
    box = {"id": 1, "label": "car"}
    enter = {"track_id": 1, "event_type": "enter", "label": "car", "zone": "Door", "dwell_time": 0}
    leave = {**enter, "event_type": "exit", "dwell_time": 90}
    cross = {"track_id": 1, "label": "car", "zone": "Gate", "direction": "in"}
    steps = [
        (FrameResult(boxes=[box]), "Car entered the view"),
        (FrameResult(boxes=[box]), None),
        (FrameResult(boxes=[box], zone_events=[enter]), "Car entered Door"),
        (FrameResult(zone_events=[leave]), "Car left Door after 1.5m"),
        (FrameResult(zone_events=[{**leave, "dwell_time": 0.2}]), None),
        (FrameResult(line_events=[cross]), "Car crossed Gate (A → B)"),
    ]
    for result, message in steps:
        assert [e["message"] for e in feed.add(result, 5.0)] == ([message] if message else [])
    feed.save()
    feed.save()
    assert list(ActivityFeed("cam").events) == list(feed.events)
    assert len(feed.events) == 4
