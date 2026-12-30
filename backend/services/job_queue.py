"""Processes uploaded videos one after another in a background thread."""

import json
import logging
import subprocess
import threading
import time
from pathlib import Path

import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from config import settings
from database import connect, update
from services.analytics_engine import AnalyticsEngine
from services.onnx_detector import DEFAULT_CONFIDENCE
from services.video_capture import encode_jpeg, shrink

logger = logging.getLogger(__name__)

POLL_SECONDS = 2
FFMPEG_FINISH_SECONDS = 900
THUMBNAIL_WIDTH = 640


def task_file(kind: str, task_id: str) -> Path:
    suffix = {"input": "mp4", "output": "mp4", "thumbnail": "jpg", "data": "json"}[kind]
    return settings.videos_dir / f"{kind}_{task_id}.{suffix}"


def delete_task_files(task_id: str) -> None:
    for kind in ("input", "output", "thumbnail", "data"):
        task_file(kind, task_id).unlink(missing_ok=True)


class Mp4Writer:
    """Writes frames as H.264, which browsers can play."""

    def __init__(self, path: Path, width: int, height: int, fps: float):
        self._path = path
        self._partial = path.with_suffix(".part")
        command = [
            get_ffmpeg_exe(), "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", f"{fps:g}",
            "-i", "pipe:0",
            # H.264 needs an even width and height
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-f", "mp4", str(self._partial),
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
        with connect() as conn:
            # The app stopped: uploads are lost, and the video in progress starts again.
            conn.execute("DELETE FROM video_tasks WHERE status = 'uploading'")
            conn.execute(
                "UPDATE video_tasks SET status = 'pending', progress = 0 "
                "WHERE status = 'processing'"
            )
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="video-jobs", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    @staticmethod
    def _update(task_id: str, **values) -> None:
        with connect() as conn:
            update(conn, "video_tasks", task_id, values)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                with connect() as conn:
                    task = conn.execute(
                        "SELECT * FROM video_tasks WHERE status = 'pending' "
                        "ORDER BY created_at, rowid LIMIT 1"
                    ).fetchone()
                if task:
                    self.run_task(task)
                    continue
            except Exception:
                logger.exception("The video queue failed")
            self._stop.wait(POLL_SECONDS)

    def run_task(self, task: dict) -> None:
        task_id = task["id"]
        self.current_task_id = task_id
        self._update(task_id, status="processing", progress=0)
        started = time.monotonic()
        try:
            finished = self._process(task)
        except Exception as e:
            known = isinstance(e, (FileNotFoundError, ValueError, RuntimeError))
            logger.error("Video %s failed: %s", task_id, e, exc_info=not known)
            self._update(task_id, status="failed", error_message=str(e))
            task_file("input", task_id).unlink(missing_ok=True)
        else:
            if finished:
                logger.info("Video %s done in %.0f s", task_id, time.monotonic() - started)
                task_file("input", task_id).unlink(missing_ok=True)
            else:
                self._update(task_id, status="pending", progress=0)
        finally:
            self.current_task_id = None

    def _process(self, task: dict) -> bool:
        """Returns False when it was stopped before the end."""
        task_id = task["id"]
        engine = AnalyticsEngine(
            model_name=task["model_name"],
            zones=task["zones"],
            classes=task["classes"],
            confidence=task["confidence_threshold"] or DEFAULT_CONFIDENCE,
        )

        capture = cv2.VideoCapture(str(task_file("input", task_id)))
        writer = None
        data_path, thumbnail = task_file("data", task_id), task_file("thumbnail", task_id)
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
                "zones": task["zones"],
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
                    if index > total_frames // 2 and not thumbnail.exists():
                        thumbnail.write_bytes(encode_jpeg(shrink(frame, THUMBNAIL_WIDTH)))

                    result = engine.process_frame(frame, now=seconds)
                    engine.draw_annotations(frame, result)
                    engine.draw_counts(frame, result)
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
                        self._update(task_id, progress=progress)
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

        self._update(
            task_id,
            status="completed",
            progress=100,
            completed_at=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
            duration=time.strftime("%H:%M:%S", time.gmtime(index / video_fps)),
            total_count=engine.total_count,
            zone_counts=engine.zone_counts,
        )
        return True


job_queue = VideoJobQueue()
