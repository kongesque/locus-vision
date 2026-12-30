"""CPU, memory, disk, detector and camera numbers for the System page and Prometheus."""

import threading
import time
from collections import deque
from pathlib import Path

import psutil

from config import settings

WINDOW_SECONDS = 10


class CameraStats:
    def __init__(self, camera_id: str, name: str):
        self.camera_id = camera_id
        self.name = name
        self.total_frames = 0
        self._frames: deque[float] = deque(maxlen=60 * WINDOW_SECONDS)

    def add_frame(self) -> None:
        self.total_frames += 1
        self._frames.append(time.monotonic())

    @property
    def fps(self) -> float:
        now = time.monotonic()
        recent = [t for t in list(self._frames) if now - t <= WINDOW_SECONDS]
        return len(recent) / max(now - recent[0], 1.0) if recent else 0.0


def _folder_size(folder: Path) -> tuple[int, int]:
    """Bytes and number of files."""
    sizes = []
    for path in folder.rglob("*"):
        try:
            if path.is_file():
                sizes.append(path.stat().st_size)
        except OSError:
            pass  # deleted while we look
    return sum(sizes), len(sizes)


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _percentile(values: list[float], percent: int) -> float:
    return values[min(len(values) - 1, round((len(values) - 1) * percent / 100))] if values else 0.0


class MetricsCollector:
    def __init__(self):
        self._lock = threading.Lock()
        self._cameras: dict[str, CameraStats] = {}
        self._inferences: deque[tuple[float, float, int, str]] = deque(maxlen=1000)
        self._processes: dict[int, psutil.Process] = {}
        psutil.cpu_percent()  # the first call only starts the measurement

    # ── Recording ────────────────────────────────────────────────

    def add_camera(self, camera_id: str, name: str) -> CameraStats:
        stats = CameraStats(camera_id, name)
        with self._lock:
            self._cameras[camera_id] = stats
        return stats

    def remove_camera(self, camera_id: str) -> None:
        with self._lock:
            self._cameras.pop(camera_id, None)

    def record_detection(self, inference_ms: float, num_detections: int, model_name: str) -> None:
        self._inferences.append((time.monotonic(), inference_ms, num_detections, model_name))

    # ── Reading ──────────────────────────────────────────────────

    def cameras(self) -> list[dict]:
        with self._lock:
            cameras = list(self._cameras.values())
        return [
            {
                "id": c.camera_id,
                "name": c.name,
                "fps": round(c.fps, 1),
                "total_frames": c.total_frames,
            }
            for c in cameras
        ]

    def detector(self) -> dict:
        """Speed of the last minute, over all models."""
        since = time.monotonic() - 60
        recent = [r for r in list(self._inferences) if r[0] > since]
        times = sorted(r[1] for r in recent)
        return {
            "model_name": ", ".join(sorted({r[3] for r in recent})) or None,
            "inference_ms": {f"p{p}": round(_percentile(times, p), 1) for p in (50, 90, 99)},
            "inferences": len(recent),
            "avg_detections": round(sum(r[2] for r in recent) / len(recent), 1) if recent else 0,
        }

    def system(self) -> dict:
        memory = psutil.virtual_memory()
        return {
            "cpu_percent": psutil.cpu_percent(),
            "memory_percent": memory.percent,
            "memory_used_mb": round(memory.used / 1024**2),
            "memory_total_mb": round(memory.total / 1024**2),
            "processes": self._own_processes(),
        }

    def _own_processes(self) -> list[dict]:
        """The backend and the ffmpeg processes it started."""
        me = psutil.Process()
        current = {p.pid: p for p in [me, *me.children(recursive=True)]}
        # Keep the old objects, they remember the last CPU reading.
        self._processes = {pid: self._processes.get(pid, p) for pid, p in current.items()}
        rows = []
        for process in self._processes.values():
            try:
                rows.append(
                    {
                        "pid": process.pid,
                        "name": "backend" if process.pid == me.pid else process.name(),
                        "cpu_percent": process.cpu_percent(),
                        "memory_mb": round(process.memory_info().rss / 1024**2, 1),
                    }
                )
            except psutil.Error:
                pass  # ended while we look
        return rows

    def storage(self) -> dict:
        disk = psutil.disk_usage(str(settings.data_dir))
        videos, video_files = _folder_size(settings.videos_dir)
        archives, _ = _folder_size(settings.archives_dir)
        return {
            "total": {
                "used_gb": round(disk.used / 1024**3, 1),
                "free_gb": round(disk.free / 1024**3, 1),
                "total_gb": round(disk.total / 1024**3, 1),
                "percent": disk.percent,
            },
            "videos": {"size_gb": round(videos / 1024**3, 2), "file_count": video_files},
            "database": {"size_mb": round(_file_size(Path(settings.database_path)) / 1024**2, 2)},
            "duckdb": {"size_mb": round(_file_size(settings.telemetry_path) / 1024**2, 2)},
            "archives": {"size_mb": round(archives / 1024**2, 2)},
        }


metrics_collector = MetricsCollector()
