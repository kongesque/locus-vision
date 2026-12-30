import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from services import zone_limits
from services.zone_limits import ZoneLimits

ZONE = {"id": "z", "name": "Queue", "type": "polygon", "max_objects": 2}


@pytest.fixture
def receiver():
    """A web server that takes messages. The first `fail` requests get an error."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if server.fail:
                server.fail -= 1
                self.send_error(500)
                return
            if self.path.startswith("/moved"):
                self.send_response(302)
                self.send_header("Location", "/")
                self.end_headers()
                return
            server.messages.append(json.loads(body))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.fail, server.messages = 0, []
    server.url = f"http://127.0.0.1:{server.server_port}/hook?token=1"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def wait_for_messages(server, count=1):
    end = time.monotonic() + 5
    while len(server.messages) < count and time.monotonic() < end:
        time.sleep(0.01)
    return server.messages


def test_limit_needs_some_seconds_and_reports_once():
    limits = ZoneLimits([ZONE])
    counts = {0: 2, 1: 3, 3: 2, 4: 3, 8: 3, 9: 4, 10: 5, 30: 5, 31: 1, 33: 3, 34: 1, 38: 1, 39: 0}
    changes = {t: limits.check({"z": n}, t) for t, n in counts.items()}
    found = [(t, c["over"], c["count"]) for t, cs in changes.items() for c in cs]
    assert found == [(9, True, 4), (39, False, 0)]
    assert changes[9][0]["text"] == "Queue has 4, more than 2"


def test_only_areas_with_a_limit_are_checked():
    zero = {**ZONE, "id": "0", "max_objects": 0}
    limits = ZoneLimits([zero, {**ZONE, "id": "l", "type": "line"}, {"id": "old", "points": []}])
    limits.check({"0": 1, "l": 9, "old": 9}, 0)
    assert [c["zone_id"] for c in limits.check({"0": 1, "l": 9, "old": 9}, 5)] == ["0"]


def test_message_is_sent_again_after_an_error(api, receiver, monkeypatch):
    monkeypatch.setattr(zone_limits, "RETRY_SECONDS", (0, 0, 0))
    zone_limits.send({"text": "nobody listens"})  # there is no address yet
    res = api.put("/api/admin/app-settings", json={"webhook_url": receiver.url})
    assert res.json()["webhook_url"] == receiver.url
    receiver.fail = 2
    zone_limits.send({"text": "hello"})
    assert wait_for_messages(receiver) == [{"text": "hello"}]


def test_webhook_settings(api, receiver):
    def save(url):
        return api.put("/api/admin/app-settings", json={"webhook_url": url}).status_code

    assert api.post("/api/admin/webhook/test").status_code == 400
    assert [save(u) for u in ("file:///etc/passwd", "ftp://a", "http://a b", "nas")] == [422] * 4
    assert save(receiver.url) == 200
    assert api.post("/api/admin/webhook/test").status_code == 200
    assert receiver.messages[0]["test"] is True
    receiver.fail = 1
    res = api.post("/api/admin/webhook/test")
    assert res.status_code == 502 and "500" in res.json()["detail"]
    assert save(receiver.url.replace("/hook", "/moved")) == 200
    assert api.post("/api/admin/webhook/test").status_code == 502
    assert save("") == 200


def test_viewers_cannot_see_the_address(anonymous):
    assert anonymous.get("/api/admin/app-settings").status_code == 401
    assert anonymous.post("/api/admin/webhook/test").status_code == 401
