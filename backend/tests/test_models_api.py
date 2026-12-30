import hashlib
import io
import time
from email.message import Message
from urllib.error import HTTPError

import pytest
from conftest import make_model

from config import DEFAULT_MODEL, settings
from services import model_manager as mm
from services.onnx_detector import get_detector


@pytest.fixture(autouse=True)
def no_old_jobs():
    mm.model_manager.jobs.clear()


def upload(api, path, name="my_model"):
    return api.put(f"/api/models/{name}", content=path.read_bytes())


def test_list(api, fake_model):
    result = api.get("/api/models").json()
    assert result["default_model"] in mm.CATALOG
    models = {m["name"]: m for m in result["models"]}
    assert not models["yolo26s-int8"]["installed"] and not models["yolo26s-int8"]["custom"]
    assert models["fake"]["installed"] and models["fake"]["custom"]
    assert api.get("/api/models/fake/classes").json() == ["person", "car"]
    assert api.get("/api/models/yolo26s-int8/classes").status_code == 404


def test_upload_and_delete(api, tmp_path):
    model = make_model(tmp_path / "x.onnx", names="['cat', 'dog']")
    res = upload(api, model)
    assert res.status_code == 201, res.text
    assert (res.json()["name"], res.json()["classes"]) == ("my_model", 2)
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
    assert upload(api, tmp_path / "nms.onnx", "-x y").status_code == 400
    (tmp_path / "empty").touch()
    assert upload(api, tmp_path / "empty").status_code == 400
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


class Answer(io.BytesIO):
    length = 0


@pytest.fixture
def release(monkeypatch, tmp_path):
    """Replaces GitHub. Change what it sends with `release["body"]` and `["length"]`."""
    body = make_model(tmp_path / "x.onnx").read_bytes()
    answer = {"body": body, "length": len(body), "urls": []}

    def urlopen(url: str, timeout: float) -> Answer:
        answer["urls"].append(url)
        if answer["body"] is None:
            raise HTTPError(url, 404, "Not Found", Message(), None)
        response = Answer(answer["body"])
        response.length = answer["length"]
        return response

    monkeypatch.setattr(mm, "urlopen", urlopen)
    entry = (*mm.CATALOG[DEFAULT_MODEL][:2], hashlib.sha256(body).hexdigest())
    monkeypatch.setitem(mm.CATALOG, DEFAULT_MODEL, entry)
    return answer


def wait_for_download(api) -> dict:
    for _ in range(100):
        job = api.get("/api/models/downloads").json()["yolo26s-int8"]
        if job["status"] != "downloading":
            return job
        time.sleep(0.05)
    raise TimeoutError


def test_download(api, release, monkeypatch):
    monkeypatch.setattr(mm, "FILE_ENDING", "-arm.onnx")
    assert api.post("/api/models/unknown/download").status_code == 404
    assert api.post("/api/models/yolo26s-int8/download").status_code == 200
    assert wait_for_download(api) == {"status": "done", "progress": 100, "error": None}
    assert release["urls"] == [f"{mm.RELEASE_URL}/yolo26s-int8-arm.onnx"]
    assert [p.name for p in settings.models_dir.iterdir()] == ["yolo26s-int8.onnx"]


def test_first_start_gets_the_default_model(install_first, release, monkeypatch):
    """Also when the network comes later, but not next to a model of the user."""
    monkeypatch.setattr(mm, "RETRY_SECONDS", 0.05)
    body, release["body"] = release["body"], None
    manager = mm.ModelManager()
    install_first(manager)
    while len(release["urls"]) < 2:
        time.sleep(0.05)
    release["body"] = body
    model = settings.models_dir / f"{DEFAULT_MODEL}.onnx"
    for _ in range(100):
        if model.exists():
            break
        time.sleep(0.05)
    assert model.exists()

    model.rename(settings.models_dir / "mine.onnx")
    tries = len(release["urls"])
    install_first(manager)
    time.sleep(0.2)
    assert len(release["urls"]) == tries


@pytest.mark.parametrize("change", [{"body": None}, {"body": b"no model"}, {"length": 10**6}])
def test_failed_download_leaves_no_file(api, release, change):
    release.update(change)
    api.post("/api/models/yolo26s-int8/download")
    job = wait_for_download(api)
    assert job["status"] == "error" and job["error"]
    assert list(settings.models_dir.iterdir()) == []


def test_only_the_released_model_is_installed(api, release, tmp_path):
    release["body"] = make_model(tmp_path / "other.onnx", classes=3).read_bytes()
    release["length"] = len(release["body"])
    api.post("/api/models/yolo26s-int8/download")
    assert "released" in wait_for_download(api)["error"]
    assert list(settings.models_dir.iterdir()) == []
