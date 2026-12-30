"""Processes uploaded videos one after another in a background thread."""

import json
import logging
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from config import settings
from services.analytics_engine import AnalyticsEngine
from services.onnx_detector import DEFAULT_CONFIDENCE

logger = logging.getLogger(__name__)

POLL_SECONDS = 2
FFMPEG_FINISH_SECONDS = 900


def task_file(kind: str, task_id: str) -> Path:
    """Path of a file of a task. Raises ValueError for IDs that could leave the folder."""
    if not task_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid task ID")
    suffix = {"input": "mp4", "output": "mp4", "thumbnail": "jpg", "data": "json"}[kind]
    return settings.videos_dir / f"{kind}_{task_id}.{suffix}"


def delete_task_files(task_id: str) -> None:
    for kind in ("input", "output", "thumbnail", "data"):
        task_file(kind, task_id).unlink(missing_ok=True)


class Mp4Writer:
    """Writes frames as H.264, which browsers can play."""

    def __init__(self, path: Path, width: int, height: int, fps: float):
        self._path = path
        self._partial = path.with_suffix(".part.mp4")
        command = [
            get_ffmpeg_exe(), "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", f"{fps:g}",
            "-i", "pipe:0",
            # H.264 needs an even width and height
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(self._partial),
        ]  # fmt: skip
        self._process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)

    def write(self, frame: np.ndarray) -> None:
        self._process.stdin.write(frame.tobytes())

    def finish(self) -> None:
        self._process.stdin.close()
        if self._process.wait(FFMPEG_FINISH_SECONDS) != 0:
            raise RuntimeError("ffmpeg could not write the result video")
        self._partial.replace(self._path)

    def cancel(self) -> None:
        """Safe to call after finish."""
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait()
        self._partial.unlink(missing_ok=True)


class VideoJobQueue:
    def __init__(self):
        self.current_task_id: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        # Jobs that were running when the app stopped start again.
        self._execute(
            "UPDATE video_tasks SET status = 'pending', progress = 0 WHERE status = 'processing'"
        )
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="video-jobs", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    def _execute(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with closing(sqlite3.connect(settings.database_path, timeout=30)) as conn, conn:
            conn.row_factory = sqlite3.Row
            return conn.execute(sql, params).fetchall()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                rows = self._execute(
                    "SELECT * FROM video_tasks WHERE status = 'pending' "
                    "ORDER BY created_at, rowid LIMIT 1"
                )
                if rows:
                    self.run_task(dict(rows[0]))
                    continue
            except Exception:
                logger.exception("The video queue failed")
            self._stop.wait(POLL_SECONDS)

    def run_task(self, task: dict) -> None:
        task_id = task["id"]
        self.current_task_id = task_id
        self._execute(
            "UPDATE video_tasks SET status = 'processing', progress = 0 WHERE id = ?", (task_id,)
        )
        started = time.monotonic()
        try:
            finished = self._process(task)
        except Exception as e:
            known = isinstance(e, (FileNotFoundError, ValueError, RuntimeError))
            logger.error("Video %s failed: %s", task_id, e, exc_info=not known)
            self._execute(
                "UPDATE video_tasks SET status = 'failed', error_message = ? WHERE id = ?",
                (str(e), task_id),
            )
        else:
            if finished:
                logger.info("Video %s done in %.0f s", task_id, time.monotonic() - started)
                task_file("input", task_id).unlink(missing_ok=True)
            else:
                self._execute(
                    "UPDATE video_tasks SET status = 'pending', progress = 0 WHERE id = ?",
                    (task_id,),
                )
        finally:
            self.current_task_id = None

    def _process(self, task: dict) -> bool:
        """Returns False when it was stopped before the end."""
        task_id = task["id"]
        zones = json.loads(task["zones"] or "[]")
        engine = AnalyticsEngine(
            model_name=task["model_name"],
            zones=zones,
            classes=json.loads(task["classes"] or "[]"),
            confidence=task["confidence_threshold"] or DEFAULT_CONFIDENCE,
        )

        capture = cv2.VideoCapture(str(task_file("input", task_id)))
        writer = None
        data_path = task_file("data", task_id)
        try:
            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            if not capture.isOpened() or not width or not height:
                raise RuntimeError("Cannot read this video file")
            video_fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
            total_frames = max(int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), 1)
            fps = min(video_fps, task["fps"] or 12)

            header = {
                "task_id": task_id,
                "filename": task["filename"],
                "model_name": engine.detector.model_name,
                "fps": fps,
                "zones": zones,
            }
            writer = Mp4Writer(task_file("output", task_id), width, height, fps)
            index = written = progress = 0
            with open(data_path, "w") as data:
                # Written frame by frame, a long video does not fit in memory.
                data.write(json.dumps(header)[:-1] + ', "frames": [')
                while not self._stop.is_set():
                    if not capture.grab():
                        break
                    seconds = index / video_fps
                    index += 1
                    if seconds < written / fps - 1e-6:
                        continue
                    ok, frame = capture.retrieve()
                    if not ok:
                        break
                    if index > total_frames // 2 and not task_file("thumbnail", task_id).exists():
                        cv2.imwrite(str(task_file("thumbnail", task_id)), frame)

                    result = engine.process_frame(frame, now=seconds)
                    engine.draw_annotations(frame, result)
                    writer.write(frame)
                    entry = {
                        "timestamp": round(seconds, 2),
                        "boxes": result.boxes,
                        "current_total_count": result.total_count,
                        "current_zone_counts": result.zone_counts,
                    }
                    data.write((", " if written else "") + json.dumps(entry))
                    written += 1

                    if (percent := min(99, index * 100 // total_frames)) > progress:
                        progress = percent
                        self._execute(
                            "UPDATE video_tasks SET progress = ? WHERE id = ?", (progress, task_id)
                        )
                data.write("]}")
            if self._stop.is_set():
                return False
            if not written:
                raise RuntimeError("The video has no readable frames")
            writer.finish()
        finally:
            capture.release()
            if writer:
                writer.cancel()

        duration = time.strftime("%H:%M:%S", time.gmtime(index / video_fps))
        self._execute(
            "UPDATE video_tasks SET status = 'completed', progress = 100, "
            "completed_at = datetime('now'), duration = ?, format = 'mp4', "
            "total_count = ?, zone_counts = ? WHERE id = ?",
            (duration, engine.total_count, json.dumps(engine.zone_counts), task_id),
        )
        return True


job_queue = VideoJobQueue()
