"""Sign up, sign in, sessions, user management and access."""

import sqlite3

from conftest import sign_in
from fastapi.testclient import TestClient

from config import settings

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


def test_signup_when_enabled(api):
    assert api.put("/api/admin/app-settings", json={"allow_signup": True}).json()["allow_signup"]
    del api.headers["Authorization"]
    assert api.post("/api/auth/register", json=VIEWER).json()["role"] == "viewer"


def test_api_needs_a_user_and_accepts_the_cookie(anonymous, api):
    token = api.headers.pop("Authorization").removeprefix("Bearer ")
    assert api.get("/api/cameras").status_code == 401
    assert api.get("/api/system/stats").status_code == 401
    api.cookies.set("access_token", token)
    assert api.get("/api/cameras").json() == []
    assert api.get("/api/system/stats").status_code == 200


def test_wrong_password_is_limited(api):
    login = {"email": "admin@example.com", "password": "wrong-pass-123"}
    codes = [api.post("/api/auth/login", json=login).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_attempts_are_counted_per_visitor(api):
    login = {"email": "admin@example.com", "password": "wrong-pass-123"}
    for _ in range(6):
        api.post("/api/auth/login", json=login)
    other = TestClient(api.app, client=("192.168.1.7", 1234))
    assert other.post("/api/auth/login", json={**login, "password": PASSWORD}).status_code == 200


def test_sessions_end_on_logout_and_after_a_month(api):
    phone, laptop = sign_in(api, "admin@example.com"), sign_in(api, "admin@example.com")

    def status(token: str) -> int:
        return api.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code

    assert api.post("/api/auth/logout").status_code == 200
    assert (status(laptop), status(phone)) == (401, 200)

    def expires(change: str | None = None) -> str:
        with sqlite3.connect(settings.database_path) as conn:
            if change:
                conn.execute("UPDATE sessions SET expires_at = datetime('now', ?)", (change,))
            return conn.execute("SELECT max(expires_at) FROM sessions").fetchone()[0]

    soon = expires("+1 day")
    assert status(phone) == 200
    assert expires() > soon  # each visit makes it longer
    expires("-1 second")
    assert status(phone) == 401


def test_change_account_and_password(api):
    add_viewer(api)
    assert api.put("/api/settings/account", json={}).status_code == 400
    assert api.put("/api/settings/account", json={"email": VIEWER["email"]}).status_code == 409
    changed = api.put("/api/settings/account", json={"name": "Boss", "email": "boss@example.com"})
    assert (changed.json()["name"], changed.json()["email"]) == ("Boss", "boss@example.com")

    wrong = {"current_password": "wrong-pass-123", "new_password": "new-pass-1234"}
    assert api.put("/api/settings/password", json=wrong).status_code == 401
    right = {**wrong, "current_password": PASSWORD}
    assert api.put("/api/settings/password", json=right).status_code == 200
    assert api.get("/api/auth/me").status_code == 401  # signed out everywhere
    login = {"email": "boss@example.com", "password": "new-pass-1234"}
    assert api.post("/api/auth/login", json=login).status_code == 200


def test_admin_manages_users(api):
    viewer = add_viewer(api)
    me = api.get("/api/auth/me").json()["id"]
    assert [u["role"] for u in api.get("/api/admin/users").json()] == ["admin", "viewer"]
    for method, path in (("PUT", "/role"), ("PUT", "/active"), ("DELETE", "")):
        body = {"role": "viewer"} if path == "/role" else None
        assert api.request(method, f"/api/admin/users/{me}{path}", json=body).status_code == 400
        assert api.request(method, f"/api/admin/users/9999{path}", json=body).status_code == 404

    assert (
        api.put(f"/api/admin/users/{viewer}/role", json={"role": "admin"}).json()["role"] == "admin"
    )
    assert not api.put(f"/api/admin/users/{viewer}/active").json()["is_active"]
    login = {"email": VIEWER["email"], "password": PASSWORD}
    assert api.post("/api/auth/login", json=login).status_code == 403
    assert api.put(f"/api/admin/users/{viewer}/active").json()["is_active"]
    assert api.delete(f"/api/admin/users/{viewer}").status_code == 200
    assert api.post("/api/auth/login", json=login).status_code == 401


def test_viewers_can_look_but_not_change(api):
    url = "rtsp://user:p@ss@10.0.0.2/live"
    api.post("/api/cameras", json={"id": "cam", "name": "Gate", "url": url})
    assert api.get("/api/cameras/cam").json()["url"] == url
    add_viewer(api)
    sign_in(api, VIEWER["email"])

    assert api.get("/api/cameras/cam").json()["url"] is None
    assert api.get("/api/cameras").json()[0]["url"] is None
    for path in (
        "/api/models",
        "/api/video/history",
        "/api/system/stats",
        "/api/livestream/cam/status",
    ):
        assert api.get(path).status_code == 200

    # Every other route that changes something or opens an address
    own = ("/api/settings/", "/api/auth/")
    checked = 0
    for path, methods in api.app.openapi()["paths"].items():
        for method in methods:
            admin_page = path.startswith("/api/admin/") or path in (
                "/api/cameras/discover",
                "/api/cameras/preview",
                "/api/cameras/{camera_id}/preview-stream",
            )
            if path.startswith(own) or (method == "get" and not admin_page):
                continue
            res = api.request(
                method.upper(), path.format(camera_id="cam", task_id="x", model_name="x", user_id=1)
            )
            assert res.status_code == 403, f"{method} {path}"
            checked += 1
    assert checked >= 15
    assert (
        api.post("/api/auth/register", json={**VIEWER, "email": "x@example.com"}).status_code == 403
    )
