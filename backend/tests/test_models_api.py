import io
import time
from email.message import Message
from urllib.error import HTTPError

import pytest
from conftest import make_model

from config import settings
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
    assert not models["yolo26-small"]["installed"] and not models["yolo26-small"]["custom"]
    assert models["fake"]["installed"] and models["fake"]["custom"]
    assert api.get("/api/models/fake/classes").json() == ["person", "car"]
    assert api.get("/api/models/yolo26-small/classes").status_code == 404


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
    return answer


def wait_for_download(api) -> dict:
    for _ in range(100):
        job = api.get("/api/models/downloads").json()["yolo26-small"]
        if job["status"] != "downloading":
            return job
        time.sleep(0.05)
    raise TimeoutError


def test_download(api, release, monkeypatch):
    monkeypatch.setattr(mm, "FILE_ENDING", "-arm.onnx")
    assert api.post("/api/models/unknown/download").status_code == 404
    assert api.post("/api/models/yolo26-small/download").status_code == 200
    assert wait_for_download(api) == {"status": "done", "progress": 100, "error": None}
    assert release["urls"] == [f"{mm.RELEASE_URL}/yolo26-small-arm.onnx"]
    assert [p.name for p in settings.models_dir.iterdir()] == ["yolo26-small.onnx"]


@pytest.mark.parametrize("change", [{"body": None}, {"body": b"no model"}, {"length": 10**6}])
def test_failed_download_leaves_no_file(api, release, change):
    release.update(change)
    api.post("/api/models/yolo26-small/download")
    job = wait_for_download(api)
    assert job["status"] == "error" and job["error"]
    assert list(settings.models_dir.iterdir()) == []
