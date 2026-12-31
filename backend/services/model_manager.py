"""The model list, and downloads from the GitHub release."""

import contextlib
import hashlib
import logging
import platform
import threading
import time
from typing import Any
from urllib.request import urlopen

from config import DEFAULT_MODEL, settings
from services.onnx_detector import OnnxDetector, model_path

logger = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/kongesque/locus-vision/releases/download/yolo26s-int8"
# Files for ARM have the same content, in the form that is fast there.
ARM = platform.machine() in ("aarch64", "arm64")
FILE_ENDING = "-arm.onnx" if ARM else ".onnx"

RETRY_SECONDS = 60

# name -> (label, size in MB, SHA-256 of the file)
CATALOG: dict[str, tuple[str, float, str]] = {
    "yolo26s-int8": (
        "YOLO26 Small",
        10.2,
        "9fb97fe18a53db45ccb683975a2d6833514c9522e9955ac92fe0296aec887eca"
        if ARM
        else "768f2c68121934190659e79e933657857a10950aa5ca6b6782a1d998986230f1",
    ),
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
        for name, (label, size_mb, _) in CATALOG.items()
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

    def install_first(self) -> None:
        """Get the default model if there is none. The network can be late after a start."""

        def install() -> None:
            while not any(settings.models_dir.glob("*.onnx")):
                job = self.start_download(DEFAULT_MODEL)
                while job["status"] == "downloading":
                    time.sleep(0.5)
                if job["status"] == "error":
                    time.sleep(RETRY_SECONDS)

        threading.Thread(target=install, daemon=True).start()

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
            with open(partial, "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != CATALOG[name][2]:
                    raise OSError("The file is not the released model")
            OnnxDetector(partial)  # checks the file
            partial.replace(target)
            job.update(status="done", progress=100)
            logger.info("Downloaded %s", target.name)
        except Exception as e:
            logger.error("Download of %s failed: %s", name, e)
            with contextlib.suppress(OSError):
                partial.unlink()  # before anybody can try again
            job.update(status="error", error=str(e) or type(e).__name__)


model_manager = ModelManager()
