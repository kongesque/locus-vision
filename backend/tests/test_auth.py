"""Sign up, sign in, sessions, user management and access."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import query, sign_in
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketDenialResponse
from starlette.websockets import WebSocketDisconnect

from reset_password import reset_password

VIEWER = {"name": "Viewer", "email": "viewer@example.com", "password": "beta-pass-123"}
PASSWORD = VIEWER["password"]


def add_viewer(api) -> int:
    res = api.post("/api/auth/register", json=VIEWER)
    assert res.status_code == 201
    return res.json()["id"]


def test_first_user_is_admin_and_the_next_needs_an_admin(anonymous):
    assert anonymous.get("/api/auth/setup-status").json() == {"needs_setup": True}
    admin = {**VIEWER, "email": "admin@example.com"}
    assert anonymous.post("/api/auth/register", json=admin).json()["role"] == "admin"
    assert anonymous.get("/api/auth/setup-status").json() == {"needs_setup": False}

    assert anonymous.post("/api/auth/register", json=VIEWER).status_code == 403
    sign_in(anonymous, "admin@example.com")
    assert anonymous.post("/api/auth/register", json=VIEWER).json()["role"] == "viewer"
    assert anonymous.post("/api/auth/register", json=VIEWER).status_code == 409


def test_reset_password(api):
    with pytest.raises(SystemExit, match="admin@example.com"):
        reset_password("nobody@example.com")
    login = {"email": "admin@example.com", "password": reset_password("Admin@example.com")}
    assert api.get("/api/auth/me").status_code == 401  # signed out everywhere
    assert api.post("/api/auth/login", json={**login, "password": PASSWORD}).status_code == 401
    assert api.post("/api/auth/login", json=login).status_code == 200


def test_signup_when_enabled(api):
    assert api.put("/api/admin/app-settings", json={"allow_signup": True}).json()["allow_signup"]
    api.cookies.clear()
    assert api.post("/api/auth/register", json=VIEWER).json()["role"] == "viewer"


def test_api_needs_a_user(anonymous):
    for path in ("/api/cameras", "/api/system/stats", "/api/analytics/export", "/api/auth/me"):
        assert anonymous.get(path).status_code == 401
    assert anonymous.get("/api/health").status_code == 200


def test_session_cookie(api):
    login = {"email": "admin@example.com", "password": PASSWORD}
    res = api.post("/api/auth/login", json=login)
    assert "token" not in res.text
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "secure" not in cookie
    proxy = {"Origin": "https://testserver"}
    cookie = api.post("/api/auth/login", json=login, headers=proxy).headers["set-cookie"]
    assert "secure" in cookie.lower()
    https = TestClient(api.app, base_url="https://testserver")
    assert "secure" in https.post("/api/auth/login", json=login).headers["set-cookie"].lower()


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": "http://testserver"}, 200),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "http://testserver:8080"}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "https://cam.home", "X-Forwarded-Host": "cam.home"}, 200),
    ],
)
def test_other_websites_cannot_change_anything(api, headers, status):
    body = {"name": "New name"}
    assert api.put("/api/settings/account", json=body, headers=headers).status_code == status
    assert api.get("/api/auth/me", headers=headers).status_code == 200


def test_wrong_password_is_limited(api):
    login = {"email": "admin@example.com", "password": "wrong-pass-123"}
    codes = [api.post("/api/auth/login", json=login).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_requests_at_the_same_time(anonymous):
    """Only one of them becomes the admin, and the sign-in limit counts all of them."""

    def post(path: str, i: int, password: str) -> int:
        data = {**VIEWER, "email": f"{i}@example.com", "password": password}
        return TestClient(anonymous.app).post(f"/api/auth/{path}", json=data).status_code

    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda i: post("register", i, PASSWORD), range(4)))
        assert sorted(codes) == [201, 403, 403, 403]
        codes = list(pool.map(lambda i: post("login", i, "wrong-pass-123"), range(10)))
        assert sorted(codes) == [401] * 5 + [429] * 5
    assert query("SELECT role FROM users") == [("admin",)]


def test_large_requests_are_stopped(anonymous):
    body = b" " * (1024**2 + 1)
    for content in (body, iter([body])):
        assert anonymous.post("/api/auth/login", content=content).status_code == 413


def test_the_last_admin_stays(api):
    assert api.delete("/api/settings/account").status_code == 400
    assert api.get("/api/auth/me").status_code == 200
    user_id = add_viewer(api)
    assert api.put(f"/api/admin/users/{user_id}", json={"role": "admin"}).status_code == 200
    assert api.delete("/api/settings/account").status_code == 200


def test_attempts_are_counted_per_visitor(api):
    login = {"email": "admin@example.com", "password": "wrong-pass-123"}
    for _ in range(6):
        api.post("/api/auth/login", json=login)
    other = TestClient(api.app, client=("192.168.1.7", 1234))
    assert other.post("/api/auth/login", json={**login, "password": PASSWORD}).status_code == 200


def test_sessions_end_on_logout_and_after_a_month(api):
    phone = TestClient(api.app)
    sign_in(phone, "admin@example.com")

    def status(client: TestClient) -> int:
        return client.get("/api/auth/me").status_code

    assert api.post("/api/auth/logout").status_code == 200
    assert (status(api), status(phone)) == (401, 200)
    assert api.post("/api/auth/logout").status_code == 200

    query("UPDATE sessions SET expires_at = datetime('now', '+1 day')")
    assert status(phone) == 200  # each visit makes it longer
    assert query("SELECT expires_at > datetime('now', '+29 days') FROM sessions") == [(1,)]
    query("UPDATE sessions SET expires_at = datetime('now', '-1 second')")
    assert status(phone) == 401


def test_change_account_and_password(api):
    add_viewer(api)
    assert api.put("/api/settings/account", json={}).status_code == 400
    assert api.put("/api/settings/account", json={"email": VIEWER["email"]}).status_code == 409
    changed = api.put("/api/settings/account", json={"name": "Boss", "email": "boss@example.com"})
    assert (changed.json()["name"], changed.json()["email"]) == ("Boss", "boss@example.com")

    wrong = {"current_password": "wrong-pass-123", "new_password": "new-pass-1234"}
    assert api.put("/api/settings/password", json=wrong).status_code == 400
    right = {**wrong, "current_password": PASSWORD}
    assert api.put("/api/settings/password", json=right).status_code == 200
    assert api.get("/api/auth/me").status_code == 401  # signed out everywhere
    sign_in(api, "boss@example.com", "new-pass-1234")


def test_admin_manages_users(api):
    viewer = add_viewer(api)
    me = api.get("/api/auth/me").json()["id"]
    assert [u["role"] for u in api.get("/api/admin/users").json()] == ["admin", "viewer"]
    for method in ("PUT", "DELETE"):
        for user_id, status in ((me, 400), (9999, 404)):
            res = api.request(method, f"/api/admin/users/{user_id}", json={"role": "viewer"})
            assert res.status_code == status

    def change(**values) -> dict:
        return api.put(f"/api/admin/users/{viewer}", json=values).json()

    assert change(role="admin")["role"] == "admin"
    phone = TestClient(api.app)
    sign_in(phone, VIEWER["email"])
    assert change(is_active=False)["is_active"] is False
    assert phone.get("/api/auth/me").status_code == 401
    login = {"email": VIEWER["email"], "password": PASSWORD}
    assert api.post("/api/auth/login", json=login).status_code == 403
    assert change(is_active=True)["is_active"] is True
    assert api.delete(f"/api/admin/users/{viewer}").status_code == 200
    assert api.post("/api/auth/login", json=login).status_code == 401


def can_connect(client, path: str, **headers) -> bool:
    try:
        with client.websocket_connect(path, headers=headers):
            return True
    except (WebSocketDisconnect, WebSocketDenialResponse):
        return False


def test_websockets_need_a_user_and_this_website(api):
    path = "/api/livestream/none"
    assert can_connect(api, path)
    assert can_connect(api, path, origin="http://testserver")
    assert not can_connect(api, path, origin="http://other.example")
    api.cookies.clear()
    assert not can_connect(api, path)


def test_viewers_can_look_but_not_change(api):
    url = "rtsp://user:p@ss@10.0.0.2/live"
    cam = api.post("/api/cameras", json={"name": "Gate", "url": url}).json()["id"]
    assert api.get(f"/api/cameras/{cam}").json()["url"] == url
    add_viewer(api)
    sign_in(api, VIEWER["email"])

    assert api.get(f"/api/cameras/{cam}").json()["url"] is None
    assert api.get("/api/cameras").json()[0]["url"] is None
    for path in ("/api/models", "/api/videos", "/api/system/stats"):
        assert api.get(path).status_code == 200
    with api.websocket_connect(f"/api/livestream/{cam}"):
        pass
    for path in ("/api/cameras/preview?source=rtsp://x", f"/api/cameras/{cam}/preview"):
        assert not can_connect(api, path)

    # Every other route that changes something or opens an address
    own = ("/api/settings/", "/api/auth/")
    checked = 0
    for path, methods in api.app.openapi()["paths"].items():
        for method in methods:
            admin_page = path.startswith("/api/admin/") or path in ("/api/cameras/discover",)
            if path.startswith(own) or (method == "get" and not admin_page):
                continue
            res = api.request(
                method.upper(), path.format(camera_id=cam, task_id="x", model_name="x", user_id=1)
            )
            assert res.status_code == 403, f"{method} {path}"
            checked += 1
    assert checked >= 15
    assert (
        api.post("/api/auth/register", json={**VIEWER, "email": "x@example.com"}).status_code == 403
    )
