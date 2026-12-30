"""Upload videos, follow their progress, and get the results."""

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from config import settings
from database import get_app_setting, get_db
from models import VideoTask, VideoTaskUpdate
from routers.auth import require_admin
from services.job_queue import delete_task_files, job_queue, task_file
from services.onnx_detector import DEFAULT_CONFIDENCE

router = APIRouter(prefix="/api/video", tags=["video"])


def _file(kind: str, task_id: str):
    try:
        return task_file(kind, task_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def _get_task(db, task_id: str) -> VideoTask:
    cursor = await db.execute("SELECT * FROM video_tasks WHERE id = ?", (task_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Task not found")
    return VideoTask(**dict(row))


@router.get("/history", response_model=list[VideoTask])
async def get_history():
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM video_tasks ORDER BY created_at DESC, rowid DESC")
        return [VideoTask(**dict(row)) for row in await cursor.fetchall()]


@router.post("/{task_id}/process", dependencies=[Depends(require_admin)])
async def process_video(
    task_id: str,
    video: UploadFile = File(...),
    zones: str = Form("[]"),
    model_name: str = Form(""),
    classes: str = Form("[]"),
    fps: int = Form(12, ge=1, le=60),
    confidence_threshold: float = Form(DEFAULT_CONFIDENCE, gt=0, lt=1),
):
    """Save a video and put it in the queue."""
    try:
        if not isinstance(json.loads(zones), list) or not isinstance(json.loads(classes), list):
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid zones or classes JSON")

    model_name = model_name or await get_app_setting("default_model")
    path = _file("input", task_id)
    async with get_db() as db:
        cursor = await db.execute("SELECT 1 FROM video_tasks WHERE id = ?", (task_id,))
        if await cursor.fetchone() or path.exists():
            raise HTTPException(status_code=409, detail="A task with this ID already exists")

        try:
            size = 0
            with open(path, "wb") as f:
                while chunk := await video.read(1024 * 1024):
                    size += len(chunk)
                    if size > settings.max_video_upload_bytes:
                        raise HTTPException(
                            status_code=413, detail="Video exceeds the upload size limit"
                        )
                    f.write(chunk)
            await db.execute(
                """INSERT INTO video_tasks
                   (id, filename, status, progress, model_name, fps,
                    confidence_threshold, zones, classes)
                   VALUES (?, ?, 'pending', 0, ?, ?, ?, ?, ?)""",
                (task_id, video.filename, model_name, fps, confidence_threshold, zones, classes),
            )
            await db.commit()
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return await _get_task(db, task_id)


@router.get("/{task_id}/status", response_model=VideoTask)
async def get_task_status(task_id: str):
    async with get_db() as db:
        return await _get_task(db, task_id)


def _send(kind: str, task_id: str, media_type: str, filename: str | None = None) -> FileResponse:
    path = _file(kind, task_id)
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
    return _send("output", task_id, "video/mp4", f"result_{task_id}.mp4")


@router.get("/{task_id}/data")
def get_data(task_id: str):
    return _send("data", task_id, "application/json", f"insights_{task_id}.json")


@router.put("/{task_id}", response_model=VideoTask, dependencies=[Depends(require_admin)])
async def update_task(task_id: str, update: VideoTaskUpdate):
    """Rename a task."""
    async with get_db() as db:
        await db.execute("UPDATE video_tasks SET name = ? WHERE id = ?", (update.name, task_id))
        await db.commit()
        return await _get_task(db, task_id)


@router.delete("/{task_id}", dependencies=[Depends(require_admin)])
async def delete_task(task_id: str):
    async with get_db() as db:
        await _get_task(db, task_id)
        if job_queue.current_task_id == task_id:
            raise HTTPException(
                status_code=409, detail="Cannot delete a task that is being processed"
            )
        await db.execute("DELETE FROM video_tasks WHERE id = ?", (task_id,))
        await db.commit()
    delete_task_files(task_id)
    return {"message": "Task deleted"}
