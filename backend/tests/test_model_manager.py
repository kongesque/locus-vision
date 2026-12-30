"""Tests for choosing and downloading model files."""

import os
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from routers.models import router
from services import model_manager as mm

BACKENDS = ["onnx_int8", "onnx_fp16", "onnx_fp32"]


@pytest.fixture
def models_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(mm, "MODELS_DIR", str(tmp_path))
    return tmp_path


def _yolo11n(catalog):
    return next(m for m in mm.get_installed_models(catalog, BACKENDS) if m["name"] == "yolo11n")


def test_download_defaults_to_fp32(monkeypatch):
    calls = []

    async def fake_start(name, precision):
        calls.append((name, precision))
        return {}

    monkeypatch.setattr(mm.model_manager, "start_download", fake_start)
    app = FastAPI()
    app.include_router(router)

    res = TestClient(app).post("/api/models/download", json={"model_name": "yolo11n"})

    assert res.status_code == 200
    assert calls == [("yolo11n", "fp32")]


def test_int8_file_does_not_count_as_installed(models_dir):
    """Otherwise the app hides the Download button and uses a model that finds nothing."""
    catalog = mm.load_model_catalog()
    (models_dir / "yolo11n_int8.onnx").touch()

    assert not _yolo11n(catalog)["installed"]
    with pytest.raises(FileNotFoundError):
        mm.resolve_model("yolo11n", catalog, BACKENDS)


def test_fp32_is_used_when_int8_is_also_there(models_dir):
    catalog = mm.load_model_catalog()
    (models_dir / "yolo11n_int8.onnx").touch()
    (models_dir / "yolo11n.onnx").touch()

    assert _yolo11n(catalog)["active_format"] == "onnx_fp32"


def test_shown_format_is_the_one_that_gets_downloaded(models_dir):
    catalog = mm.load_model_catalog()
    for model in mm.get_installed_models(catalog, BACKENDS):
        if model["available_formats"]:
            assert model["available_formats"][0] == "onnx_fp32"
