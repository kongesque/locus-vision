"""Add, change and delete cameras, and preview their picture."""

import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException

from database import connect, get_app_setting, insert, update
from models import CameraCreate, CameraResponse, CameraUpdate, MessageResponse
from routers.auth import get_current_user, require_admin
from routers.livestream import get_camera_row, mjpeg_response
from services import history
from services.livestream_manager import livestream_manager
from services.video_capture import LiveCapture, encode_jpeg, list_usb_cameras, open_capture

router = APIRouter(prefix="/api/cameras", tags=["cameras"])
admin_only = [Depends(require_admin)]

PREVIEW_INTERVAL = 0.1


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
def preview_source(source: str):
    """Picture of a camera that is not saved yet."""
    return _preview(source)


@router.get("/{camera_id}/preview-stream", dependencies=admin_only)
def preview_camera(camera_id: str):
    """Picture of a saved camera, without detection."""
    camera = get_camera_row(camera_id)
    return _preview(camera["device_id"] or camera["url"] or "")


@router.get("", response_model=list[CameraResponse])
def list_cameras(user: dict = Depends(get_current_user)):
    with connect() as conn:
        rows = conn.execute("SELECT * FROM cameras ORDER BY created_at DESC").fetchall()
    return [_visible(row, user) for row in rows]


@router.get("/{camera_id}", response_model=CameraResponse)
def get_camera(camera_id: str, user: dict = Depends(get_current_user)):
    return _visible(get_camera_row(camera_id), user)


@router.post("", response_model=CameraResponse, status_code=201, dependencies=admin_only)
def create_camera(camera: CameraCreate):
    values = camera.model_dump()
    values["id"] = uuid.uuid4().hex
    values["model_name"] = camera.model_name or get_app_setting("default_model")
    with connect() as conn:
        insert(conn, "cameras", values)
    return _apply(values["id"])


@router.put("/{camera_id}", response_model=CameraResponse, dependencies=admin_only)
def update_camera(camera_id: str, data: CameraUpdate):
    values = data.model_dump(exclude_none=True)
    if values:
        with connect() as conn:
            update(conn, "cameras", camera_id, values)
    return _apply(camera_id, restart=bool(values.keys() - {"name", "status"}))


def _apply(camera_id: str, restart: bool = False) -> dict:
    """An active camera runs all the time, a draft does not."""
    camera = get_camera_row(camera_id)
    if restart or camera["status"] != "active":
        livestream_manager.stop(camera_id)
    if camera["status"] == "active":
        livestream_manager.get_or_start(camera)
    return camera


@router.delete("/{camera_id}", response_model=MessageResponse, dependencies=admin_only)
def delete_camera(camera_id: str):
    get_camera_row(camera_id)
    livestream_manager.stop(camera_id)
    with connect() as conn:
        conn.execute("DELETE FROM cameras WHERE id = ?", (camera_id,))
        history.delete_camera(conn, camera_id)
    return {"message": "Camera deleted"}
