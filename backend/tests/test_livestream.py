"""Cameras and live streams, with a small HTTP camera on this computer."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

import cv2
import numpy as np
import pytest
from conftest import query, sign_in
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from config import DEFAULT_MODEL
from services import zone_limits
from services.activity_feed import ActivityFeed
from services.analytics_engine import FrameResult
from services.livestream_manager import livestream_manager
from services.onnx_detector import OnnxDetector
from services.video_capture import open_capture, shrink, why_no_picture

SQUARE = [{"x": x, "y": y} for x, y in ((0.2, 0), (0.8, 0), (0.8, 1), (0.2, 1))]


class HttpCamera(BaseHTTPRequestHandler):
    """An MJPEG camera with a moving box."""

    problem = None

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        try:
            for i in range(10_000):
                if self.problem == "off":
                    return
                while self.problem == "hung":
                    time.sleep(0.05)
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
    body = {
        "name": "Gate",
        "url": camera_url,
        "model_name": fake_model,
        "zones": [{"id": "z", "name": "Door", "points": SQUARE}],
    }
    res = api.post("/api/cameras", json=body)
    assert res.status_code == 201
    yield res.json()["id"]
    livestream_manager.stop_all()


def wait_until(check, seconds: float = 10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.05)
    raise TimeoutError


def start(api, camera_id: str):
    return livestream_manager.get_or_start(api.get(f"/api/cameras/{camera_id}").json())


def receive(socket, kind: str) -> dict:
    """The next message of this type."""
    while True:
        message = socket.receive()
        if message["type"] == "websocket.close":
            raise WebSocketDisconnect
        if message.get("text") and (data := json.loads(message["text"]))["type"] == kind:
            return data


def receive_picture(socket) -> bytes:
    while not (picture := socket.receive().get("bytes")):
        pass
    return picture


def test_capture():
    with pytest.raises(ValueError):
        open_capture("/etc/passwd")
    with pytest.raises(ValueError):
        open_capture("")
    started = time.monotonic()
    assert open_capture("http://127.0.0.1:9/none").read() == (False, None)
    assert time.monotonic() - started < 5


def test_reason_for_no_picture(camera_url):
    assert "does not answer" in why_no_picture("rtsp://user:secret@127.0.0.1:9/x")
    assert "does not answer" in why_no_picture("rtsp:///x")
    assert "does not answer" in why_no_picture("rtsp://camera:port/x")
    assert "sends no video" in why_no_picture(camera_url)
    assert "USB" in why_no_picture("/dev/video9")


def test_capture_gives_the_newest_frame(camera_url):
    capture = open_capture(camera_url)
    ok, frame = capture.read()
    assert ok and frame.shape == (120, 160, 3)
    time.sleep(0.5)
    started = time.monotonic()
    assert capture.read()[0] and capture.read()[0]
    assert time.monotonic() - started < 1
    capture.release()


@pytest.mark.parametrize(
    ("size", "expected"),
    [((640, 480), (640, 480)), ((1920, 1080), (1280, 720)), ((3840, 2160), (1280, 720))],
)
def test_large_pictures_are_shrunk(size, expected):
    frame = np.full((size[1], size[0], 3), 90, np.uint8)
    small = shrink(frame)
    assert small.shape == (expected[1], expected[0], 3)
    assert (small == 90).all()


def test_live_camera(api, camera):
    stream = start(api, camera)
    wait_until(lambda: stream.stats.total_frames > 5)
    (stats,) = api.get("/api/system/stats").json()["cameras"]
    assert (stats["id"], stats["name"]) == (camera, "Gate")
    metrics = api.get("/api/metrics").text
    assert f'locusvision_camera_fps{{camera="{camera}"}}' in metrics
    assert "locusvision_active_cameras 1" in metrics

    livestream_manager.stop(camera)
    assert not stream._thread.is_alive()
    assert query("SELECT camera_id, zone_id, direction FROM visits") == [(camera, "z", None)]
    assert query("SELECT camera_id, sum(count) > 0 FROM heatmap") == [(camera, 1)]
    assert ActivityFeed(camera).events[-1]["message"] == "Car entered Door"


def test_counts_for_prometheus(api, camera):
    line = {"id": "l", "name": 'Way "A"', "type": "line", "points": SQUARE[:2]}
    api.put(f"/api/cameras/{camera}", json={"zones": [{"id": "z", "points": SQUARE}, line]})
    stream = start(api, camera)

    def counts() -> dict[str, str]:
        lines = api.get("/api/metrics").text.replace(camera, "cam").splitlines()
        return dict(
            s.rsplit(" ", 1)
            for s in lines
            if s.startswith(("locusvision_zone", "locusvision_line"))
        )

    area, way = '{camera="cam",zone="z",name=""}', 'camera="cam",zone="l",name="Way \\"A\\""'
    wait_until(lambda: counts()[f"locusvision_zone_visits_today{area}"] == "1")
    assert counts()[f"locusvision_zone_objects{area}"] in ("0", "1")
    for direction in ("in", "out"):
        assert f'locusvision_line_crossings_today{{{way},direction="{direction}"}}' in counts()
    stream._set_status("offline")
    assert not any("zone_objects" in name for name in counts())


def test_viewers_get_pictures_and_events(api, camera):
    stream = start(api, camera)
    wait_until(lambda: stream.feed.events)
    with api.websocket_connect(f"/api/livestream/{camera}") as socket:
        assert receive(socket, "events")["events"][-1]["message"] == "Car entered Door"
        update = receive(socket, "counts")
        assert update["today"] == update["now"] == {"z": 1}
        assert not any(v.waiting for v in stream._viewers)
        for size in ("large", "small", "large"):
            socket.send_text(size)
            (box,) = receive(socket, "boxes")["boxes"]
            assert (box["label"], box["state"]) == ("car", "inside")
            assert 0 < box["x"] < box["x"] + box["w"] < 1
            assert receive_picture(socket).startswith(b"\xff\xd8")
        # Without a new request there is no other picture.
        frames = stream.stats.total_frames
        wait_until(lambda: stream.stats.total_frames > frames + 5)
        assert not any(v.waiting for v in stream._viewers)
        socket.send_text("large")  # the page is open again
        assert receive_picture(socket).startswith(b"\xff\xd8")
        livestream_manager.stop(camera)
        with pytest.raises(WebSocketDisconnect):
            receive(socket, "none")
    wait_until(lambda: not stream._viewers)


def test_pictures_do_not_wait_for_the_model(api, camera, monkeypatch):
    look = OnnxDetector.look

    def slow_look(*args):
        time.sleep(0.4)
        return look(*args)

    monkeypatch.setattr(OnnxDetector, "look", slow_look)
    stream = start(api, camera)
    wait_until(lambda: stream.feed.events)
    with api.websocket_connect(f"/api/livestream/{camera}") as socket:
        looks, started = stream.stats.total_frames, time.monotonic()
        for _ in range(10):
            socket.send_text("small")
            assert receive(socket, "boxes")["boxes"]
            receive_picture(socket)
        assert time.monotonic() - started < 2
        assert stream.stats.total_frames - looks < 6
    wait_until(lambda: not stream._pictures)  # nobody watches


def test_pictures_use_the_frames_of_the_model(camera_url):
    never = float("inf")
    capture = open_capture(camera_url)
    assert capture.read()[0]
    capture.next = never
    time.sleep(0.1)
    now = time.monotonic()
    assert capture.picture(now, never, now + 0.3) is None  # the model needs none
    now = time.monotonic()
    capture.next = now + 0.2
    frame, taken = capture.picture(now, never, now + 5)
    capture.next = never
    assert capture.read()[1] is frame
    assert capture.taken == taken
    now = time.monotonic()
    assert capture.picture(now, now, now + 5)  # it waited long enough
    capture.release()


def test_connections_close_when_a_session_ends(api, camera):
    start(api, camera)
    user = {"name": "Viewer", "email": "viewer@example.com", "password": "beta-pass-123"}
    user_id = api.post("/api/auth/register", json=user).json()["id"]
    viewer = TestClient(api.app)
    for end in (
        lambda: viewer.post("/api/auth/logout"),
        lambda: api.put(f"/api/admin/users/{user_id}", json={"is_active": False}),
    ):
        sign_in(viewer, user["email"])
        with viewer.websocket_connect(f"/api/livestream/{camera}") as socket:
            receive(socket, "status")
            assert end().status_code == 200
            with pytest.raises(WebSocketDisconnect):
                receive(socket, "none")


def test_quiet_connections_get_pings(api, fake_model, monkeypatch):
    monkeypatch.setattr("services.viewer.PING_SECONDS", 0.05)
    body = {"name": "Gone", "url": "http://127.0.0.1:9/x", "model_name": fake_model}
    camera = api.post("/api/cameras", json=body).json()["id"]
    start(api, camera)
    with api.websocket_connect(f"/api/livestream/{camera}") as socket:
        assert receive(socket, "ping")
    livestream_manager.stop(camera)


def test_unreachable_camera_says_why(api, fake_model, monkeypatch, caplog):
    monkeypatch.setattr("services.livestream_manager.RETRY_SECONDS", 0.05)
    body = {"name": "Gone", "url": "http://127.0.0.1:9/x", "model_name": fake_model}
    stream = start(api, api.post("/api/cameras", json=body).json()["id"])
    message = why_no_picture("http://127.0.0.1:9/x")
    wait_until(lambda: stream.status["message"] == message)
    since = stream.status["since"]
    time.sleep(0.3)  # several tries, but one line in the log
    assert caplog.text.count(message) == 1
    with api.websocket_connect(f"/api/livestream/{stream.id}") as socket:
        assert receive(socket, "status") == {
            "type": "status",
            "state": "offline",
            "message": message,
            "since": since,
        }
        update = receive(socket, "counts")
        assert (update["today"], update["now"]) == ({"view": 0}, {})
    started = time.monotonic()
    livestream_manager.stop(stream.id)
    assert time.monotonic() - started < 2


def test_camera_comes_back(api, camera, monkeypatch):
    """After it was off, and after it hung without closing the connection."""
    monkeypatch.setattr("services.video_capture.STALL_SECONDS", 0.3)
    stream = start(api, camera)
    for problem in ("off", "hung"):
        wait_until(lambda: stream.counts["now"] == {"z": 1})
        monkeypatch.setattr(HttpCamera, "problem", problem)
        lost = time.time()
        wait_until(lambda: stream.status["message"] == "Connection lost.")
        assert abs(stream.status["since"] - lost) < 0.2
        assert (stream.counts["now"], stream.counts["today"]["z"]) == ({}, 1)
        monkeypatch.setattr(HttpCamera, "problem", None)
    wait_until(lambda: stream.status["state"] == "live")


def test_camera_that_hangs_stops_at_once_and_keeps_its_counts(api, camera, monkeypatch):
    stream = start(api, camera)
    wait_until(lambda: stream.counts["now"] == {"z": 1})
    monkeypatch.setattr(HttpCamera, "problem", "hung")
    time.sleep(0.3)
    count = stream.counts["today"]
    started = time.monotonic()
    livestream_manager.stop(camera)
    assert time.monotonic() - started < 1 and not stream._thread.is_alive()
    assert start(api, camera).counts["today"] == count


def test_camera_that_is_not_running(api):
    with api.websocket_connect("/api/livestream/none") as socket:
        with pytest.raises(WebSocketDisconnect):
            receive(socket, "none")


def test_camera_crud(api, camera):
    stream = start(api, camera)
    assert (
        api.put(f"/api/cameras/{camera}", json={"name": "Yard", "status": "active"}).json()["name"]
        == "Yard"
    )
    assert livestream_manager.get(camera) is stream
    assert api.get("/api/system/stats").json()["cameras"][0]["name"] == "Yard"
    changed = api.put(f"/api/cameras/{camera}", json={"confidence_threshold": 0.4}).json()
    assert changed["confidence_threshold"] == 0.4
    changed = api.put(f"/api/cameras/{camera}", json={"small_objects": True}).json()
    assert changed["small_objects"] is True
    assert livestream_manager.get(camera)._engine_options["small_objects"]
    assert livestream_manager.get(camera) not in (stream, None)  # started again
    api.put(f"/api/cameras/{camera}", json={"status": "draft"})
    assert livestream_manager.get(camera) is None

    assert [c["id"] for c in api.get("/api/cameras").json()] == [camera]
    assert api.delete(f"/api/cameras/{camera}").status_code == 200
    assert query("SELECT * FROM visits") == query("SELECT * FROM heatmap") == []
    for method in ("GET", "PUT", "DELETE"):
        assert api.request(method, f"/api/cameras/{camera}", json={}).status_code == 404
    assert query("SELECT * FROM livestream_events") == []


def test_active_cameras_start_with_the_app(api, camera):
    with api:
        assert livestream_manager.get(camera) is None  # still a draft
        api.put(f"/api/cameras/{camera}", json={"status": "active"})
        assert livestream_manager.get(camera)
    assert livestream_manager.get(camera) is None
    with api:
        wait_until(lambda: livestream_manager.get(camera).stats.total_frames > 2)


def test_new_camera_keeps_its_threshold(api):
    body = {"name": "Cam", "url": "rtsp://x", "confidence_threshold": 0.6}
    camera = api.post("/api/cameras", json=body).json()
    assert (camera["confidence_threshold"], camera["model_name"]) == (0.6, DEFAULT_MODEL)


def test_preview(api, camera, camera_url):
    params = f"source={quote(camera_url)}"
    for path in (f"/api/cameras/preview?{params}", f"/api/cameras/{camera}/preview"):
        with api.websocket_connect(path) as socket:
            for _ in range(2):
                socket.send_text("large")
                assert receive_picture(socket).startswith(b"\xff\xd8")


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("/etc/passwd", "Use an rtsp:// or http:// address"),
        ("http://127.0.0.1:9/x", "The camera does not answer."),
    ],
)
def test_preview_says_what_is_wrong(api, source, message):
    with api.websocket_connect(f"/api/cameras/preview?source={quote(source)}") as socket:
        status = receive(socket, "status")
        assert status["state"] == "offline" and status["message"].startswith(message)
        with pytest.raises(WebSocketDisconnect):
            receive(socket, "none")


def test_two_objects_that_enter_together_are_two_events():
    enter = {"event_type": "enter", "label": "person", "zone": "Door", "dwell_time": 0}
    events = ActivityFeed("cam").add(FrameResult(zone_events=[enter, enter]), 5.0)
    assert len({(e["timestamp"], e["message"]) for e in events}) == 2


def test_feed_messages():
    feed = ActivityFeed("cam")
    box = {"id": 1, "label": "car"}
    enter = {"track_id": 1, "event_type": "enter", "label": "car", "zone": "Door", "dwell_time": 0}
    leave = {**enter, "event_type": "exit", "dwell_time": 90}
    cross = {"track_id": 1, "label": "car", "zone": "Gate", "direction": "in", "wrong_way": False}
    steps = [
        (FrameResult(boxes=[box]), None),
        (FrameResult(zone_events=[enter]), "Car entered Door"),
        (FrameResult(zone_events=[leave]), "Car left Door after 1.5m"),
        (FrameResult(zone_events=[{**leave, "dwell_time": 0.2}]), None),
        (FrameResult(line_events=[cross]), "Car crossed Gate (in)"),
        (
            FrameResult(line_events=[{**cross, "wrong_way": True}]),
            "Car crossed Gate (wrong way, in)",
        ),
    ]
    for result, message in steps:
        assert [e["message"] for e in feed.add(result, 5.0)] == ([message] if message else [])
    feed.save()
    feed.save()
    assert list(ActivityFeed("cam").events) == list(feed.events)
    assert len(feed.events) == 4


def test_zone_over_its_limit(api, camera, monkeypatch):
    sent = []
    monkeypatch.setattr(zone_limits, "HOLD_SECONDS", 0)
    monkeypatch.setattr(zone_limits, "send", sent.append)
    zone = {"id": "z", "name": "Door", "points": SQUARE, "max_objects": 0}
    assert api.put(f"/api/cameras/{camera}", json={"zones": [zone]}).status_code == 200
    stream = start(api, camera)
    wait_until(lambda: sent)
    assert sent[0]["text"] == "Gate: Door has 1, more than 0"
    assert (sent[0]["camera"], sent[0]["zone_id"], sent[0]["over"]) == ("Gate", "z", True)
    assert "over_limit" in [e["type"] for e in stream.feed.events]


def test_camera_that_is_offline(api, camera, monkeypatch):
    sent = []
    monkeypatch.setattr(zone_limits, "send", sent.append)
    stream = start(api, camera)
    wait_until(lambda: stream.stats.total_frames)
    monkeypatch.setattr(HttpCamera, "problem", "off")
    wait_until(lambda: stream.status["state"] == "offline")
    time.sleep(1.5)  # it tries again, but tells nobody yet
    assert not sent
    monkeypatch.setattr("services.livestream_manager.OFFLINE_SECONDS", 0)
    wait_until(lambda: sent)
    livestream_manager.stop(camera)
    stream = start(api, camera)  # like after a change of the address
    wait_until(lambda: stream.status["state"] == "offline")
    monkeypatch.setattr(HttpCamera, "problem", None)
    wait_until(lambda: len(sent) == 2)
    assert [message["offline"] for message in sent] == [True, False]
    assert sent[0]["text"].startswith("Gate: Offline. ")
    assert [e["type"] for e in stream.feed.events if "line" in e["type"]] == ["offline", "online"]
