import json
import shutil

import cv2
import pytest
from conftest import make_video

from config import settings
from services.job_queue import VideoJobQueue, task_file

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is missing")


def upload(api, video, task_id="task-1", **form):
    with open(video, "rb") as f:
        return api.post(
            f"/api/video/{task_id}/process",
            files={"video": ("clip.mp4", f)},
            data={"model_name": "fake", **form},
        )


def run_next(api, task_id="task-1") -> dict:
    VideoJobQueue().run_task(api.get(f"/api/video/{task_id}/status").json())
    return api.get(f"/api/video/{task_id}/status").json()


@needs_ffmpeg
def test_process_a_video(api, fake_model, tmp_path):
    # An odd size, and 30 fps in but 12 fps out
    video = make_video(tmp_path / "v.mp4", frames=60, fps=30, size=(161, 121))
    square = [{"x": x, "y": y} for x, y in ((0.2, 0), (0.8, 0), (0.8, 1), (0.2, 1))]
    zones = json.dumps([{"id": "z", "name": "All", "points": square}])
    assert upload(api, video, fps=12, zones=zones).json()["status"] == "pending"

    task = run_next(api)
    assert (task["status"], task["progress"], task["error_message"]) == ("completed", 100, None)
    assert (task["duration"], task["total_count"]) == ("00:00:02", 1)
    assert json.loads(task["zone_counts"]) == {"z": 1}

    result = tmp_path / "result.mp4"
    result.write_bytes(api.get("/api/video/task-1/result").content)
    capture = cv2.VideoCapture(str(result))
    frames, fps = capture.get(cv2.CAP_PROP_FRAME_COUNT), capture.get(cv2.CAP_PROP_FPS)
    assert fps == 12
    assert frames / fps == pytest.approx(2, abs=0.1)  # as long as the original

    data = api.get("/api/video/task-1/data").json()
    assert len(data["frames"]) == frames and data["fps"] == 12
    assert data["frames"][1]["timestamp"] == pytest.approx(1 / 12, abs=0.04)
    assert data["frames"][0]["boxes"][0]["label"] == "car"
    assert api.get("/api/video/task-1/thumbnail").headers["content-type"] == "image/jpeg"
    assert not task_file("input", "task-1").exists()

    assert api.delete("/api/video/task-1").status_code == 200
    assert list(settings.videos_dir.iterdir()) == []
    assert api.get("/api/video/history").json() == []


def test_unreadable_video(api, fake_model, tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"no video")
    upload(api, tmp_path / "v.mp4")
    task = run_next(api)
    assert task["status"] == "failed"
    assert task["error_message"] == "Cannot read this video file"
    assert api.get("/api/video/task-1/result").status_code == 404


def test_missing_model(api, tmp_path):
    upload(api, make_video(tmp_path / "v.mp4"))
    assert "not installed" in run_next(api)["error_message"]


def test_upload_checks(api, tmp_path, monkeypatch):
    video = make_video(tmp_path / "v.mp4", frames=2)
    assert upload(api, video, zones="{").status_code == 400
    assert upload(api, video, zones="{}").status_code == 400
    assert upload(api, video, fps=0).status_code == 422
    assert upload(api, video, task_id="a.b").status_code == 400
    assert upload(api, video).status_code == 200
    assert upload(api, video).status_code == 409

    monkeypatch.setattr(settings, "max_video_upload_bytes", 10)
    assert upload(api, video, task_id="big").status_code == 413
    assert [p.name for p in settings.videos_dir.iterdir()] == ["input_task-1.mp4"]


def test_rename(api, tmp_path):
    upload(api, make_video(tmp_path / "v.mp4", frames=2))
    assert api.put("/api/video/task-1", json={"name": "Gate"}).json()["name"] == "Gate"
    assert api.put("/api/video/other", json={"name": "Gate"}).status_code == 404


def test_jobs_continue_after_a_restart(api, tmp_path):
    upload(api, make_video(tmp_path / "v.mp4", frames=2))
    queue = VideoJobQueue()
    queue._execute("UPDATE video_tasks SET status = 'processing', progress = 40")
    queue._loop = lambda: None  # do not process it here
    queue.start()
    queue.stop()
    task = api.get("/api/video/task-1/status").json()
    assert (task["status"], task["progress"]) == ("pending", 0)


def test_delete_all_media(api, tmp_path):
    upload(api, make_video(tmp_path / "v.mp4", frames=2))
    api.post("/api/cameras", json={"id": "cam", "name": "Cam", "url": "rtsp://x"})
    try:
        assert api.delete("/api/admin/media").status_code == 200
    finally:
        from services.job_queue import job_queue

        job_queue.stop()
    assert api.get("/api/video/history").json() == api.get("/api/cameras").json() == []
    assert list(settings.videos_dir.iterdir()) == []
