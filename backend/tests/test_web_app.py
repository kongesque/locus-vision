"""The server also serves the built web app."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from main import WebApp


@pytest.fixture
def web(tmp_path):
    (tmp_path / "index.html").write_text("the app")
    (tmp_path / "icon.svg").write_text("icon")
    files = tmp_path / "_app" / "immutable"
    files.mkdir(parents=True)
    (files / "a.js").write_text("code")
    app = FastAPI()
    app.mount("/", WebApp(directory=tmp_path, html=True))
    return TestClient(app)


def test_files_and_pages(web):
    for path in ("/", "/livestream/abc", "/login"):
        page = web.get(path)
        assert (page.text, page.headers["cache-control"]) == ("the app", "no-cache")
        assert page.headers["x-frame-options"] == "DENY"
    assert web.get("/icon.svg").text == "icon"
    assert "immutable" in web.get("/_app/immutable/a.js").headers["cache-control"]


def test_missing_files_and_routes_are_not_pages(web):
    for path in ("/_app/immutable/old.js", "/api/none"):
        assert web.get(path).status_code == 404
    assert web.get("/..%2f..%2f..%2f..%2fetc/passwd").text == "the app"
