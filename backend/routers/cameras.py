"""Add, change and delete cameras, and preview their picture."""

import asyncio
import sqlite3
import uuid

from fastapi import APIRouter, Depends, HTTPException

from database import get_app_setting, get_db
from models import CameraCreate, CameraResponse, CameraUpdate
from routers.auth import get_current_user, require_admin
from routers.livestream import mjpeg_response
from services.livestream_manager import encode_jpeg, livestream_manager
from services.video_capture import LiveCapture, list_usb_cameras, open_capture

router = APIRouter(prefix="/api/cameras", tags=["cameras"])
admin_only = [Depends(require_admin)]

PREVIEW_INTERVAL = 0.1


async def _get_camera(db, camera_id: str) -> dict:
    cursor = await db.execute("SELECT * FROM cameras WHERE id = ?", (camera_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Camera not found")
    return dict(row)


def _visible(camera: dict, user: dict) -> dict:
    """Only admins see the address, which can hold a password."""
    return camera if user["role"] == "admin" else {**camera, "url": None}


async def _pictures(capture: LiveCapture):
    try:
        while True:
            ok, frame = await asyncio.to_thread(capture.read)
            if not ok:
                return
            yield await asyncio.to_thread(encode_jpeg, frame)
            await asyncio.sleep(PREVIEW_INTERVAL)
    finally:
        capture.release()


def _preview(source: str):
    try:
        return mjpeg_response(_pictures(open_capture(source)))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/discover", dependencies=admin_only)
def discover_cameras() -> list[dict[str, str]]:
    """USB cameras on this computer."""
    return list_usb_cameras()


@router.get("/preview", dependencies=admin_only)
async def preview_source(source: str):
    """Picture of a camera that is not saved yet."""
    return _preview(source)


@router.get("/{camera_id}/preview-stream", dependencies=admin_only)
async def preview_camera(camera_id: str):
    """Picture of a saved camera, without detection."""
    async with get_db() as db:
        camera = await _get_camera(db, camera_id)
    return _preview(camera["device_id"] or camera["url"] or "")


@router.get("", response_model=list[CameraResponse])
async def list_cameras(user: dict = Depends(get_current_user)):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM cameras ORDER BY created_at DESC")
        return [_visible(dict(row), user) for row in await cursor.fetchall()]


@router.get("/{camera_id}", response_model=CameraResponse)
async def get_camera(camera_id: str, user: dict = Depends(get_current_user)):
    async with get_db() as db:
        return _visible(await _get_camera(db, camera_id), user)


@router.post("", response_model=CameraResponse, dependencies=admin_only)
async def create_camera(camera: CameraCreate):
    values = camera.model_dump()
    values["id"] = camera.id or str(uuid.uuid4())
    values["model_name"] = camera.model_name or await get_app_setting("default_model")
    values["status"] = "draft"
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    async with get_db() as db:
        try:
            await db.execute(
                f"INSERT INTO cameras ({columns}) VALUES ({marks})", tuple(values.values())
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="A camera with this ID already exists")
        await db.commit()
        return await _get_camera(db, values["id"])


@router.put("/{camera_id}", response_model=CameraResponse, dependencies=admin_only)
async def update_camera(camera_id: str, update: CameraUpdate):
    """An active camera runs all the time, and starts again when its settings change."""
    updates = update.model_dump(exclude_none=True)
    async with get_db() as db:
        await _get_camera(db, camera_id)
        if updates:
            columns = ", ".join(f"{column} = ?" for column in updates)
            await db.execute(
                f"UPDATE cameras SET {columns}, updated_at = datetime('now') WHERE id = ?",
                (*updates.values(), camera_id),
            )
            await db.commit()
        camera = await _get_camera(db, camera_id)
    if updates.keys() - {"name", "status"}:
        await asyncio.to_thread(livestream_manager.stop, camera_id)
    if camera["status"] == "active":
        livestream_manager.get_or_start(camera)
    return camera


@router.delete("/{camera_id}", dependencies=admin_only)
async def delete_camera(camera_id: str):
    async with get_db() as db:
        await _get_camera(db, camera_id)
        await db.execute("DELETE FROM cameras WHERE id = ?", (camera_id,))
        await db.commit()
        await asyncio.to_thread(livestream_manager.stop, camera_id)
        await db.execute("DELETE FROM livestream_events WHERE camera_id = ?", (camera_id,))
        await db.commit()
    return {"message": "Camera deleted"}
