"""The model list, and downloads from the GitHub release."""

import asyncio
import logging
from typing import Any

import httpx

from config import settings
from services.onnx_detector import OnnxDetector, model_path

logger = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/kongesque/locus-vision/releases/download/models-v1"

# name -> (label, size in MB). The file is <name>.onnx in the release.
CATALOG: dict[str, tuple[str, float]] = {
    "yolo26n-int8": ("YOLO26 Nano INT8", 3.3),
    "yolo26s-int8": ("YOLO26 Small INT8", 11.5),
    "yolo26m-int8": ("YOLO26 Medium INT8", 22.5),
    "yolo26n": ("YOLO26 Nano", 9.8),
    "yolo26s": ("YOLO26 Small", 38.2),
    "yolo26m": ("YOLO26 Medium", 81.9),
    "yolo11n-int8": ("YOLO11 Nano INT8", 3.3),
    "yolo11s-int8": ("YOLO11 Small INT8", 10.2),
    "yolo11m-int8": ("YOLO11 Medium INT8", 21.1),
    "yolo11n": ("YOLO11 Nano", 10.7),
    "yolo11s": ("YOLO11 Small", 38.1),
    "yolo11m": ("YOLO11 Medium", 80.7),
    "yolo11l": ("YOLO11 Large", 101.7),
    "yolo11x": ("YOLO11 Extra Large", 228.1),
    "yolov8n": ("YOLOv8 Nano", 12.9),
    "yolov8s": ("YOLOv8 Small", 44.9),
}


def list_models() -> list[dict[str, Any]]:
    """All catalog models, then the user's own files."""
    installed = {p.stem: p for p in settings.models_dir.glob("*.onnx")}
    models = [
        {
            "name": name,
            "label": label,
            "size_mb": size_mb,
            "installed": name in installed,
            "custom": False,
        }
        for name, (label, size_mb) in CATALOG.items()
    ]
    models += [
        {
            "name": name,
            "label": name,
            "size_mb": round(path.stat().st_size / 1e6, 1),
            "installed": True,
            "custom": True,
        }
        for name, path in sorted(installed.items())
        if name not in CATALOG
    ]
    return models


class ModelManager:
    """Downloads catalog models in the background."""

    def __init__(self):
        self.jobs: dict[str, dict[str, Any]] = {}
        self._tasks: set[asyncio.Task] = set()

    async def start_download(self, name: str) -> dict[str, Any]:
        if name not in CATALOG:
            raise ValueError(f"Unknown model: {name}")
        job = self.jobs.get(name)
        if job and job["status"] == "downloading":
            return job

        self.jobs[name] = {"status": "downloading", "progress": 0, "error": None}
        task = asyncio.create_task(self._download(name))
        self._tasks.add(task)  # asyncio only keeps a weak reference
        task.add_done_callback(self._tasks.discard)
        return self.jobs[name]

    async def _download(self, name: str) -> None:
        job = self.jobs[name]
        target = model_path(name)
        partial = target.with_suffix(".part")
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
                async with client.stream("GET", f"{RELEASE_URL}/{name}.onnx") as resp:
                    resp.raise_for_status()
                    total = int(resp.headers.get("content-length", 0))
                    done = 0
                    with open(partial, "wb") as f:
                        async for chunk in resp.aiter_bytes(65536):
                            f.write(chunk)
                            done += len(chunk)
                            if total:
                                job["progress"] = round(done / total * 100)
            await asyncio.to_thread(OnnxDetector, partial)
            partial.replace(target)
            job.update(status="done", progress=100)
            logger.info("Downloaded %s", target.name)
        except Exception as e:
            logger.error("Download of %s failed: %s", name, e)
            job.update(status="error", error=str(e) or type(e).__name__)
        finally:
            partial.unlink(missing_ok=True)


model_manager = ModelManager()
