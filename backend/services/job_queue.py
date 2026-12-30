"""Processes uploaded videos one after another in a background thread."""

import json
import logging
import threading
import time
from pathlib import Path

import cv2

from config import settings
from database import connect, update
from services.analytics_engine import AnalyticsEngine
from services.counts import add_counts, no_counts
from services.video_capture import encode_jpeg, shrink

logger = logging.getLogger(__name__)

POLL_SECONDS = 2


def task_file(kind: str, task_id: str) -> Path:
    suffix = {"input": "mp4", "thumbnail": "jpg", "data": "json"}[kind]
    return settings.videos_dir / f"{kind}_{task_id}.{suffix}"


def delete_task_files(task_id: str) -> None:
    for kind in ("input", "thumbnail", "data"):
        task_file(kind, task_id).unlink(missing_ok=True)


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
            message = str(e) if known else "Unexpected error. The log of the server has more."
            logger.error("Video %s failed: %s", task_id, e, exc_info=not known)
            self._update(task_id, status="failed", error_message=message)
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
            confidence=task["confidence_threshold"],
            small_objects=task["small_objects"],
        )

        counts = no_counts(task["zones"])
        capture = cv2.VideoCapture(str(task_file("input", task_id)))
        data_path, thumbnail = task_file("data", task_id), task_file("thumbnail", task_id)
        try:
            if not capture.isOpened():
                raise RuntimeError("Cannot read this video file")
            video_fps = capture.get(cv2.CAP_PROP_FPS)
            if not 0.1 <= video_fps <= 1000:  # broken files
                video_fps = 25.0
            total_frames = max(int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), 1)
            fps = min(video_fps, task["fps"])

            header = {
                "task_id": task_id,
                "filename": task["filename"],
                "model_name": engine.detector.model_name,
                "fps": fps,
                "zones": task["zones"],
            }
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
                        thumbnail.write_bytes(encode_jpeg(shrink(frame)))

                    result = engine.process_frame(frame, now=seconds)
                    add_counts(counts, result)
                    entry = {
                        "timestamp": round(seconds, 2),
                        "boxes": result.boxes,
                        "counts": counts,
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
        finally:
            capture.release()

        self._update(
            task_id,
            status="completed",
            progress=100,
            completed_at=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
            duration=time.strftime("%H:%M:%S", time.gmtime(index / video_fps)),
            zone_counts=counts,
        )
        return True


job_queue = VideoJobQueue()
