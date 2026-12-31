import os

import cv2
import pytest
from conftest import make_video, query

from config import settings
from services import uploads
from services.job_queue import VideoJobQueue, task_file


def upload(api, video, **values) -> str:
    """Returns the ID of the new video."""
    body = {"filename": "clip.mp4", "model_name": "fake", **values}
    res = api.post("/api/videos", json=body)
    assert (res.status_code, res.json()["status"]) == (201, "uploading")
    task_id = res.json()["id"]
    res = api.put(f"/api/videos/{task_id}/file", content=video.read_bytes())
    assert (res.status_code, res.json()["status"]) == (200, "pending")
    return task_id


def run_next(api, task_id: str) -> dict:
    VideoJobQueue().run_task(api.get(f"/api/videos/{task_id}").json())
    return api.get(f"/api/videos/{task_id}").json()


def test_process_a_video(api, fake_model, tmp_path):
    # 30 fps in, but 12 fps out
    video = make_video(tmp_path / "v.mp4", frames=60, fps=30)
    square = [{"x": x, "y": y} for x, y in ((0.2, 0), (0.8, 0), (0.8, 1), (0.2, 1))]
    zones = [{"id": "z", "name": "All", "points": square}]
    task_id = upload(api, video, fps=12, zones=zones)

    task = run_next(api, task_id)
    assert (task["status"], task["progress"], task["error_message"]) == ("completed", 100, None)
    assert task["duration"] == "00:00:02"
    assert task["zone_counts"] == {"z": 1}

    data = api.get(f"/api/videos/{task_id}/data").json()
    assert data["frames"][-1]["counts"] == {"z": 1}
    assert len(data["frames"]) == pytest.approx(24, abs=1) and data["fps"] == 12
    assert data["frames"][1]["timestamp"] == pytest.approx(1 / 12, abs=0.04)
    assert data["frames"][0]["boxes"][0]["label"] == "car"
    assert api.get(f"/api/videos/{task_id}/thumbnail").headers["content-type"] == "image/jpeg"
    assert not task_file("input", task_id).exists()

    assert api.delete(f"/api/videos/{task_id}").status_code == 200
    assert list(settings.videos_dir.iterdir()) == []
    assert api.get("/api/videos").json() == []


def test_unreadable_video(api, fake_model, tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"no video")
    task_id = upload(api, tmp_path / "v.mp4")
    task = run_next(api, task_id)
    assert task["status"] == "failed"
    assert task["error_message"] == "Cannot read this video file"
    assert api.get(f"/api/videos/{task_id}/data").status_code == 404
    assert [p.name for p in settings.videos_dir.iterdir()] == []


def test_missing_model(api, tmp_path):
    task_id = upload(api, make_video(tmp_path / "v.mp4"))
    assert "not installed" in run_next(api, task_id)["error_message"]


@pytest.mark.parametrize("wrong", [{"zones": "[]"}, {"zones": [{}]}, {"fps": 0}, {"classes": 1}])
def test_wrong_settings(api, wrong):
    assert api.post("/api/videos", json={"filename": "a.mp4", **wrong}).status_code == 422


def test_failed_uploads_leave_nothing(api, tmp_path, monkeypatch):
    video = make_video(tmp_path / "v.mp4", frames=2).read_bytes()

    def send(body: bytes) -> int:
        task_id = api.post("/api/videos", json={"filename": "a.mp4"}).json()["id"]
        return api.put(f"/api/videos/{task_id}/file", content=body).status_code

    assert send(b"") == 400
    monkeypatch.setattr(settings, "max_video_upload_bytes", 10)
    assert send(video) == 413
    assert api.get("/api/videos").json() == []
    assert list(settings.videos_dir.iterdir()) == []


def test_a_file_is_only_sent_once(api, tmp_path):
    task_id = upload(api, make_video(tmp_path / "v.mp4", frames=2))
    assert api.put(f"/api/videos/{task_id}/file", content=b"x").status_code == 409
    assert api.put("/api/videos/none/file", content=b"x").status_code == 404
    assert task_file("input", task_id).stat().st_size > 1


def test_rename(api, tmp_path):
    task_id = upload(api, make_video(tmp_path / "v.mp4", frames=2))
    assert api.put(f"/api/videos/{task_id}", json={"name": "Gate"}).json()["name"] == "Gate"
    assert api.put("/api/videos/other", json={"name": "Gate"}).status_code == 404


def test_after_a_restart(api, tmp_path):
    task_id = upload(api, make_video(tmp_path / "v.mp4", frames=2))
    query("UPDATE video_tasks SET status = 'processing', progress = 40")
    api.post("/api/videos", json={"filename": "lost.mp4"})  # stopped during the upload
    queue = VideoJobQueue()
    queue._loop = lambda: None  # do not process it here
    queue.start()
    queue.stop()
    (task,) = api.get("/api/videos").json()
    assert (task["id"], task["status"], task["progress"]) == (task_id, "pending", 0)


def test_delete_all_media(api, tmp_path):
    upload(api, make_video(tmp_path / "v.mp4", frames=2))
    api.post("/api/cameras", json={"name": "Cam", "url": "rtsp://x"})
    try:
        assert api.delete("/api/admin/media").status_code == 200
    finally:
        from services.job_queue import job_queue

        job_queue.stop()
    assert api.get("/api/videos").json() == api.get("/api/cameras").json() == []
    assert list(settings.videos_dir.iterdir()) == []


def test_unexpected_errors_have_no_details(api, fake_model, tmp_path, monkeypatch):
    def fail(self, task):
        raise OSError("/a/path")

    monkeypatch.setattr(VideoJobQueue, "_process", fail)
    task = run_next(api, upload(api, make_video(tmp_path / "v.mp4")))
    assert task["status"] == "failed" and "/a/path" not in task["error_message"]


def test_no_upload_without_enough_space(api, monkeypatch):
    monkeypatch.setattr(uploads, "KEEP_FREE_BYTES", 10**18)
    task_id = api.post("/api/videos", json={"filename": "a.mp4"}).json()["id"]
    assert api.put(f"/api/videos/{task_id}/file", content=b"data").status_code == 507
    assert api.get("/api/videos").json() == []


def test_video_with_a_broken_speed(api, fake_model, tmp_path, monkeypatch):
    get = cv2.VideoCapture.get
    monkeypatch.setattr(
        cv2.VideoCapture,
        "get",
        lambda self, p: float("nan") if p == cv2.CAP_PROP_FPS else get(self, p),
    )
    task_id = upload(api, make_video(tmp_path / "v.mp4"))
    assert run_next(api, task_id)["status"] == "completed"


def test_cameras_do_not_wait_for_an_upload(api, monkeypatch):
    """Each piece is on the disk before the next. Saving counts would wait for all of them."""
    monkeypatch.setattr(uploads, "BUFFER_SIZE", 1000)
    on_disk = []
    monkeypatch.setattr(os, "fsync", lambda fd: on_disk.append(os.fstat(fd).st_size))
    task_id = api.post("/api/videos", json={"filename": "a.mp4"}).json()["id"]
    pieces = (b"x" * 1500 for _ in range(3))
    assert api.put(f"/api/videos/{task_id}/file", content=pieces).status_code == 200
    assert on_disk[-1] == 4500
