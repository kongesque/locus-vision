"""Add, change and delete cameras, and preview their picture."""

import threading
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, WebSocket

from database import connect, get_app_setting, insert, update
from models import (
    CameraCreate,
    CameraResponse,
    CameraUpdate,
    CheckResponse,
    CheckUpdate,
    MessageResponse,
)
from routers.auth import get_current_user, require_admin
from services import history
from services.counts import no_counts
from services.livestream_manager import livestream_manager
from services.video_capture import encode_jpeg, list_usb_cameras, open_capture, why_no_picture
from services.viewer import Viewer, status_message

router = APIRouter(prefix="/api/cameras", tags=["cameras"])
admin_only = [Depends(require_admin)]

PREVIEW_INTERVAL = 0.1
# Other values change how much is counted.
COUNTING = (
    "url",
    "device_id",
    "model_name",
    "fps",
    "confidence_threshold",
    "small_objects",
    "classes",
)


def _get_row(camera_id: str) -> dict:
    with connect() as conn:
        camera = conn.execute("SELECT * FROM cameras WHERE id = ?", (camera_id,)).fetchone()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera


def _counting(camera: dict) -> list:
    zones = [[zone[key] for key in ("id", "type", "points", "classes")] for zone in camera["zones"]]
    return [zones, *(camera[key] for key in COUNTING)]


def _visible(camera: dict, user: dict) -> dict:
    """Only admins see the address, which can hold a password."""
    return camera if user["role"] == "admin" else {**camera, "url": None}


def _show_preview(source: str, viewer: Viewer) -> None:
    """Send pictures without detection, in a thread of its own."""
    try:
        capture = open_capture(source)
    except ValueError as e:
        error = str(e)
    else:
        while not viewer.closed:
            ok, frame = capture.read()
            if not ok:
                break
            if viewer.waiting:
                viewer.send(status_message("live"))
                viewer.send_picture(encode_jpeg(frame))
            time.sleep(PREVIEW_INTERVAL)
        capture.release()
        error = "" if viewer.closed else why_no_picture(source)
    viewer.send(status_message("offline", error))
    viewer.close()


async def _preview(socket: WebSocket, source: str) -> None:
    await socket.accept()
    viewer = Viewer()
    threading.Thread(target=_show_preview, args=(source, viewer), daemon=True).start()
    await viewer.serve(socket)


@router.get("/discover", dependencies=admin_only)
def discover_cameras() -> list[dict[str, str]]:
    """USB cameras on this computer."""
    return list_usb_cameras()


@router.websocket("/preview", dependencies=admin_only)
async def preview_source(socket: WebSocket, source: str):
    """Picture of a camera that is not saved yet."""
    await _preview(socket, source)


@router.websocket("/{camera_id}/preview", dependencies=admin_only)
async def preview_camera(socket: WebSocket, camera: dict = Depends(_get_row)):
    """Picture of a saved camera, without detection."""
    await _preview(socket, camera["device_id"] or camera["url"] or "")


@router.get("", response_model=list[CameraResponse])
def list_cameras(user: dict = Depends(get_current_user)):
    with connect() as conn:
        rows = conn.execute("SELECT * FROM cameras ORDER BY created_at DESC").fetchall()
    return [_visible(row, user) for row in rows]


@router.get("/{camera_id}", response_model=CameraResponse)
def get_camera(camera_id: str, user: dict = Depends(get_current_user)):
    return _visible(_get_row(camera_id), user)


@router.post("", response_model=CameraResponse, status_code=201, dependencies=admin_only)
def create_camera(camera: CameraCreate):
    values = camera.model_dump()
    values["id"] = uuid.uuid4().hex
    values["counting_since"] = time.time()
    values["model_name"] = camera.model_name or get_app_setting("default_model")
    with connect() as conn:
        insert(conn, "cameras", values)
    return _apply(values["id"])


@router.put("/{camera_id}", response_model=CameraResponse, dependencies=admin_only)
def update_camera(camera_id: str, data: CameraUpdate):
    values = data.model_dump(exclude_none=True)
    if values:
        old = _get_row(camera_id)
        if _counting({**old, **values}) != _counting(old):
            values["counting_since"] = time.time()
        with connect() as conn:
            update(conn, "cameras", camera_id, values)
    return _apply(camera_id, restart=bool(values.keys() - {"name", "status"}))


def _apply(camera_id: str, restart: bool = False) -> dict:
    """An active camera runs all the time, a draft does not."""
    camera = _get_row(camera_id)
    if restart or camera["status"] != "active":
        livestream_manager.stop(camera_id)
    if camera["status"] == "active":
        livestream_manager.get_or_start(camera)
    return camera


@router.get(
    "/{camera_id}/checks",
    response_model=list[CheckResponse],
    dependencies=[Depends(get_current_user)],
)
def get_checks(camera: dict = Depends(_get_row)):
    """Counts by hand since the camera counts in this way."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM checks WHERE camera_id = ? AND time >= ?",
            (camera["id"], camera["counting_since"]),
        ).fetchall()


@router.put("/{camera_id}/checks", response_model=list[CheckResponse], dependencies=admin_only)
def save_checks(checks: list[CheckUpdate], camera: dict = Depends(_get_row)):
    """Replaces the older check of the same counts."""
    if not {check.count for check in checks} <= no_counts(camera["zones"]).keys():
        raise HTTPException(status_code=409, detail="The zones have changed. Count again.")
    now = time.time()
    with connect() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO checks VALUES (?, ?, ?, ?, ?)",
            [(camera["id"], c.count, now, c.by_hand, c.by_locus) for c in checks],
        )
    return get_checks(camera)


@router.delete("/{camera_id}", response_model=MessageResponse, dependencies=admin_only)
def delete_camera(camera_id: str):
    _get_row(camera_id)
    livestream_manager.stop(camera_id)
    with connect() as conn:
        conn.execute("DELETE FROM cameras WHERE id = ?", (camera_id,))
        history.delete_camera(conn, camera_id)
    return {"message": "Camera deleted"}
