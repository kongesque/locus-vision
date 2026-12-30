"""Live pictures, counts and events of a camera."""

from fastapi import APIRouter, WebSocket

from services.livestream_manager import livestream_manager
from services.viewer import Viewer

router = APIRouter(prefix="/api/livestream", tags=["livestream"])


@router.websocket("/{camera_id}")
async def watch(socket: WebSocket, camera_id: str):
    """See `Viewer` for the protocol. Closes at once when the camera is not running."""
    await socket.accept()
    viewer = Viewer()
    stream = livestream_manager.get(camera_id)
    if stream:
        stream.add_viewer(viewer)
    else:
        viewer.close()
    try:
        await viewer.serve(socket)
    finally:
        if stream:
            stream.remove_viewer(viewer)
