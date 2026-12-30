"""Runs all tests in a temporary data folder, never in the real one."""

import asyncio
import os
import tempfile
from pathlib import Path

_data = tempfile.TemporaryDirectory(prefix="locus-test-")
os.environ["LOCUS_DATA_DIR"] = _data.name
os.environ["LOCUS_DATABASE_PATH"] = ""

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import onnx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from onnx import TensorProto, helper  # noqa: E402

from config import BASE_DIR, settings  # noqa: E402
from database import get_db, init_db  # noqa: E402
from services import onnx_detector  # noqa: E402
from services.telemetry import TABLES, telemetry  # noqa: E402

REAL_MODEL = BASE_DIR / "data" / "models" / "yolo11n.onnx"


@pytest.fixture(autouse=True)
def clean_data():
    """Empty databases and folders for each test."""

    async def reset():
        await init_db()
        async with get_db() as db:
            for table in ("users", "cameras", "video_tasks", "livestream_events", "app_settings"):
                await db.execute(f"DELETE FROM {table}")
            await db.commit()
        await init_db()  # puts the default settings back

    asyncio.run(reset())
    for table in TABLES:
        telemetry.query(f"DELETE FROM {table}")
    for folder in (settings.models_dir, settings.videos_dir, settings.archives_dir):
        for path in folder.iterdir():
            path.unlink()
    onnx_detector._detectors.clear()


@pytest.fixture
def anonymous():
    """The API without a signed-in user."""
    from main import app
    from routers.auth import _failed_logins

    _failed_logins.clear()
    return TestClient(app)


def sign_in(client: TestClient, email: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": "beta-pass-123"})
    token = res.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return token


@pytest.fixture
def api(anonymous):
    """The API with a signed-in admin."""
    user = {"name": "Admin", "email": "admin@example.com", "password": "beta-pass-123"}
    assert anonymous.post("/api/auth/register", json=user).status_code == 201
    sign_in(anonymous, user["email"])
    return anonymous


@pytest.fixture
def real_model() -> str:
    """Name of the real YOLO11n model."""
    if not REAL_MODEL.exists():
        pytest.skip(f"{REAL_MODEL} is missing")
    (settings.models_dir / "yolo11n.onnx").symlink_to(REAL_MODEL)
    return "yolo11n"


def make_model(
    path: Path,
    classes: int = 2,
    names: str | None = None,
    boxes: tuple = (),
    shape: tuple | None = None,
    task: str | None = None,
) -> Path:
    """
    Write a small model that always gives the same output, like a YOLO export.
    `boxes` are (center x, center y, w, h, class) in a 64 x 64 input.
    """
    output = np.zeros(shape or (1, 4 + classes, 84), dtype=np.float32)
    for i, (x, y, w, h, class_id) in enumerate(boxes):
        output[0, :4, i] = x, y, w, h
        output[0, 4 + class_id, i] = 0.9
    graph = helper.make_graph(
        [helper.make_node("Constant", [], ["output"], value=onnx.numpy_helper.from_array(output))],
        "yolo",
        [helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 64, 64])],
        [helper.make_tensor_value_info("output", TensorProto.FLOAT, output.shape)],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8)
    for key, value in (("names", names), ("task", task)):
        if value:
            entry = model.metadata_props.add()
            entry.key, entry.value = key, value
    onnx.save(model, str(path))
    return path


@pytest.fixture
def fake_model() -> str:
    """Name of a model that always finds one car in the middle."""
    make_model(
        settings.models_dir / "fake.onnx",
        names="{0: 'person', 1: 'car'}",
        boxes=[(32, 32, 16, 16, 1)],
    )
    return "fake"


def make_video(path: Path, frames: int = 30, fps: int = 30, size: tuple = (160, 120)) -> Path:
    """A video with a moving box."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(frames):
        frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        x = i * 3 % (size[0] - 40)
        cv2.rectangle(frame, (x, 30), (x + 40, 90), (255, 255, 255), -1)
        writer.write(frame)
    writer.release()
    return path
