"""Live video (MJPEG), live events (SSE) and status of a camera."""

import asyncio
import json
import time

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from database import connect
from services.activity_feed import ActivityFeed
from services.livestream_manager import LiveStream, livestream_manager

router = APIRouter(prefix="/api/livestream", tags=["livestream"])

PING_SECONDS = 15


def mjpeg_response(pictures) -> StreamingResponse:
    async def parts():
        async for picture in pictures:
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + picture + b"\r\n"

    return StreamingResponse(parts(), media_type="multipart/x-mixed-replace; boundary=frame")


def get_camera_row(camera_id: str) -> dict:
    with connect() as conn:
        camera = conn.execute("SELECT * FROM cameras WHERE id = ?", (camera_id,)).fetchone()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera


def _stream(camera_id: str) -> LiveStream:
    """The running stream of a camera. Starts it if needed."""
    return livestream_manager.get(camera_id) or livestream_manager.get_or_start(
        get_camera_row(camera_id)
    )


@router.get("/{camera_id}/video")
async def video(camera_id: str):
    stream = await run_in_threadpool(_stream, camera_id)

    async def pictures():
        if stream.last_picture:
            yield stream.last_picture
        async for picture in stream.video.listen():
            yield picture

    return mjpeg_response(pictures())


@router.get("/{camera_id}/events")
async def events(camera_id: str):
    stream = await run_in_threadpool(_stream, camera_id)

    async def messages():
        listener = stream.events.listen()
        pending = asyncio.ensure_future(anext(listener))
        try:
            yield ": connected\n\n"
            while True:
                done, _ = await asyncio.wait({pending}, timeout=PING_SECONDS)
                if done:
                    try:
                        event = pending.result()
                    except StopAsyncIteration:
                        return
                    yield f"data: {json.dumps(event)}\n\n"
                    pending = asyncio.ensure_future(anext(listener))
                else:
                    yield ": ping\n\n"
        finally:
            pending.cancel()

    return StreamingResponse(messages(), media_type="text/event-stream")


@router.get("/{camera_id}/status")
def status(camera_id: str):
    """Start time and speed, so they survive a page reload."""
    stream = livestream_manager.get(camera_id)
    if not stream:
        return {"is_active": False, "started_at": None, "uptime_seconds": 0, "fps": 0}
    return {
        "is_active": True,
        "started_at": stream.started_at,
        "uptime_seconds": round(time.time() - stream.started_at),
        "fps": round(stream.stats.fps, 1),
    }


@router.get("/{camera_id}/recent-events")
def recent_events(camera_id: str, limit: int = Query(50, ge=1, le=200)):
    """Newest events first."""
    stream = livestream_manager.get(camera_id)
    feed = stream.feed if stream else ActivityFeed(camera_id)
    return {"events": list(feed.events)[::-1][:limit]}
