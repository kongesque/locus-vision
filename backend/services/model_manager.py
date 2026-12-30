"""The model list, and downloads from the GitHub release."""

import logging
import platform
import threading
from typing import Any
from urllib.request import urlopen

from config import settings
from services.onnx_detector import OnnxDetector, model_path

logger = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/kongesque/locus-vision/releases/download/models-v2"
# Files for ARM have the same content, in the form that is fast there.
FILE_ENDING = "-arm.onnx" if platform.machine() in ("aarch64", "arm64") else ".onnx"

# name -> (label, size in MB)
CATALOG: dict[str, tuple[str, float]] = {
    "yolo26s-480x288-int8": ("YOLO26 Small (recommended)", 10.2),
    "yolo26s-640x384-int8": ("YOLO26 Small, for small objects", 10.3),
    "yolo26s-int8": ("YOLO26 Small, for square or upright pictures", 10.3),
    "yolo26m-int8": ("YOLO26 Medium, for the most detail", 21.4),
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

    def start_download(self, name: str) -> dict[str, Any]:
        if name not in CATALOG:
            raise ValueError(f"Unknown model: {name}")
        job = self.jobs.get(name)
        if not job or job["status"] != "downloading":
            job = self.jobs[name] = {"status": "downloading", "progress": 0, "error": None}
            threading.Thread(target=self._download, args=(name, job), daemon=True).start()
        return job

    def _download(self, name: str, job: dict[str, Any]) -> None:
        target = model_path(name)
        partial = target.with_suffix(".part")
        try:
            with urlopen(f"{RELEASE_URL}/{name}{FILE_ENDING}", timeout=60) as answer:
                total, done = answer.length or 0, 0
                with open(partial, "wb") as f:
                    while chunk := answer.read(65536):
                        f.write(chunk)
                        done += len(chunk)
                        if total:
                            job["progress"] = round(done / total * 100)
            if done < total:
                raise OSError("The connection was lost")
            OnnxDetector(partial)  # checks the file
            partial.replace(target)
            job.update(status="done", progress=100)
            logger.info("Downloaded %s", target.name)
        except Exception as e:
            logger.error("Download of %s failed: %s", name, e)
            job.update(status="error", error=str(e) or type(e).__name__)
        finally:
            partial.unlink(missing_ok=True)


model_manager = ModelManager()
