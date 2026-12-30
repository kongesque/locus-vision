"""Upload videos, follow their progress, and get the results."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from config import settings
from database import connect, get_app_setting, insert, update
from models import MessageResponse, VideoCreate, VideoResponse, VideoUpdate
from routers.auth import require_admin
from services.job_queue import delete_task_files, job_queue, task_file
from services.uploads import save_body

router = APIRouter(prefix="/api/videos", tags=["videos"])
admin_only = [Depends(require_admin)]


def _get_task(task_id: str) -> dict:
    with connect() as conn:
        task = conn.execute("SELECT * FROM video_tasks WHERE id = ?", (task_id,)).fetchone()
    if not task:
        raise HTTPException(status_code=404, detail="Video not found")
    return task


def _delete(task_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM video_tasks WHERE id = ?", (task_id,))
    delete_task_files(task_id)


@router.get("", response_model=list[VideoResponse])
def list_videos():
    """Newest first."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM video_tasks ORDER BY created_at DESC, rowid DESC"
        ).fetchall()


@router.post("", response_model=VideoResponse, status_code=201, dependencies=admin_only)
def create_video(video: VideoCreate):
    """First step of an upload. Send the file to /api/videos/{id}/file next."""
    values = video.model_dump()
    values["id"] = uuid.uuid4().hex
    values["status"] = "uploading"
    values["model_name"] = video.model_name or get_app_setting("default_model")
    with connect() as conn:
        insert(conn, "video_tasks", values)
    return _get_task(values["id"])


@router.put("/{task_id}/file", response_model=VideoResponse, dependencies=admin_only)
async def upload_file(task_id: str, request: Request):
    """The video file as the request body. Then the video waits in the queue."""
    task = await run_in_threadpool(_get_task, task_id)
    if task["status"] != "uploading":
        raise HTTPException(status_code=409, detail="This video is already uploaded")
    try:
        await save_body(request, task_file("input", task_id), settings.max_video_upload_bytes)
    except BaseException:
        _delete(task_id)
        raise

    def queue() -> dict:
        with connect() as conn:
            found = update(conn, "video_tasks", task_id, {"status": "pending"})
        if not found:  # it was deleted during the upload
            delete_task_files(task_id)
        return _get_task(task_id)

    return await run_in_threadpool(queue)


@router.get("/{task_id}", response_model=VideoResponse)
def get_video(task_id: str):
    return _get_task(task_id)


@router.put("/{task_id}", response_model=VideoResponse, dependencies=admin_only)
def rename_video(task_id: str, data: VideoUpdate):
    with connect() as conn:
        update(conn, "video_tasks", task_id, data.model_dump())
    return _get_task(task_id)


@router.delete("/{task_id}", response_model=MessageResponse, dependencies=admin_only)
def delete_video(task_id: str):
    _get_task(task_id)
    if job_queue.current_task_id == task_id:
        raise HTTPException(status_code=409, detail="This video is being processed")
    _delete(task_id)
    return {"message": "Video deleted"}


def _send(kind: str, task_id: str, media_type: str, filename: str | None = None) -> FileResponse:
    _get_task(task_id)
    path = task_file(kind, task_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path, media_type=media_type, filename=filename, content_disposition_type="inline"
    )


@router.get("/{task_id}/thumbnail")
def get_thumbnail(task_id: str):
    return _send("thumbnail", task_id, "image/jpeg")


@router.get("/{task_id}/result")
def get_result(task_id: str):
    """The video with boxes and counts."""
    return _send("output", task_id, "video/mp4", f"result_{task_id}.mp4")


@router.get("/{task_id}/data")
def get_data(task_id: str):
    """All boxes and counts, frame by frame."""
    return _send("data", task_id, "application/json", f"insights_{task_id}.json")
