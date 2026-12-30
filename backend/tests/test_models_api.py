import time

import httpx
import pytest
from conftest import make_model

from config import settings
from services import model_manager as mm
from services.onnx_detector import get_detector


@pytest.fixture(autouse=True)
def no_old_jobs():
    mm.model_manager.jobs.clear()


def upload(api, path, filename=None):
    return api.post(
        "/api/models/upload", files={"file": (filename or path.name, path.read_bytes())}
    )


def test_list(api, fake_model):
    result = api.get("/api/models").json()
    assert result["default_model"] == "yolo11n-int8"
    models = {m["name"]: m for m in result["models"]}
    assert not models["yolo11n"]["installed"] and not models["yolo11n"]["custom"]
    assert models["fake"]["installed"] and models["fake"]["custom"]
    assert api.get("/api/models/fake/classes").json() == ["person", "car"]
    assert api.get("/api/models/yolo11n/classes").status_code == 404


def test_upload_and_delete(api, tmp_path):
    model = make_model(tmp_path / "-my model.onnx", names="['cat', 'dog']")
    res = upload(api, model)
    assert res.status_code == 200, res.text
    assert res.json()["name"] == "my_model" and res.json()["classes"] == 2
    assert upload(api, model).status_code == 409

    get_detector("my_model")
    assert api.delete("/api/models/my_model").status_code == 200
    assert api.delete("/api/models/my_model").status_code == 404
    with pytest.raises(FileNotFoundError):
        get_detector("my_model")


def test_upload_of_unusable_files(api, tmp_path):
    res = upload(api, make_model(tmp_path / "nms.onnx", shape=(1, 300, 6)))
    assert res.status_code == 400
    assert "nms=False" in res.json()["detail"]
    assert upload(api, tmp_path / "nms.onnx", "model.pt").status_code == 400
    assert list(settings.models_dir.iterdir()) == []


def test_upload_size_limit(api, tmp_path, monkeypatch):
    monkeypatch.setattr("routers.models.MAX_UPLOAD_SIZE", 10)
    assert upload(api, make_model(tmp_path / "big.onnx")).status_code == 413
    assert list(settings.models_dir.iterdir()) == []


def test_deleting_a_model_keeps_models_with_a_similar_name(api):
    for name in ("yolo11n", "yolo11n_mine"):
        make_model(settings.models_dir / f"{name}.onnx")
    api.delete("/api/models/yolo11n")
    assert [p.name for p in settings.models_dir.iterdir()] == ["yolo11n_mine.onnx"]


@pytest.fixture
def release(monkeypatch, tmp_path):
    """Replaces GitHub. Set `release["body"]` to what it should send."""
    answer = {"body": make_model(tmp_path / "x.onnx").read_bytes(), "status": 200, "urls": []}

    def handle(request: httpx.Request) -> httpx.Response:
        answer["urls"].append(str(request.url))
        return httpx.Response(answer["status"], content=answer["body"])

    client = httpx.AsyncClient
    monkeypatch.setattr(
        mm.httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(handle), **kw)
    )
    return answer


def wait_for_download(api) -> dict:
    for _ in range(100):
        job = api.get("/api/models/downloads").json()["yolo11n"]
        if job["status"] != "downloading":
            return job
        time.sleep(0.05)
    raise TimeoutError


def test_download(api, release):
    with api:  # keeps the server loop running
        assert api.post("/api/models/unknown/download").status_code == 404
        assert api.post("/api/models/yolo11n/download").json()["status"] == "downloading"
        assert wait_for_download(api) == {"status": "done", "progress": 100, "error": None}
    assert release["urls"] == [f"{mm.RELEASE_URL}/yolo11n.onnx"]
    assert [p.name for p in settings.models_dir.iterdir()] == ["yolo11n.onnx"]


@pytest.mark.parametrize("change", [{"status": 404}, {"body": b"half a file"}])
def test_failed_download_leaves_no_file(api, release, change):
    release.update(change)
    with api:
        api.post("/api/models/yolo11n/download")
        job = wait_for_download(api)
    assert job["status"] == "error" and job["error"]
    assert list(settings.models_dir.iterdir()) == []
