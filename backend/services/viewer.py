"""The connection of one open page to a camera. All pages use this same protocol."""

import asyncio
import time
from collections.abc import Callable

from fastapi import WebSocket, WebSocketDisconnect

from services.video_capture import PICTURE_WIDTH

PING_SECONDS = 4  # the page connects again after a longer silence
QUEUE_SIZE = 100


def status_message(state: str, message: str = "", since: float | None = None) -> dict:
    """
    The state is "connecting", "live" or "offline". The message says why it is offline,
    or why the counts can be wrong, and `since` is the time of the last picture.
    """
    return {"type": "status", "state": state, "message": message, "since": since}


class Viewer:
    """
    Sends JSON messages, and JPEG pictures as binary messages.

    The page asks for each picture, "small" or "large", when it has shown the last
    one. So a slow network gets fewer pictures instead of late ones, and nothing is
    drawn for pages in the background.
    """

    def __init__(self):
        self._loop = asyncio.get_running_loop()
        self._queue: asyncio.Queue = asyncio.Queue(QUEUE_SIZE)
        self.width = 0  # of the pictures that the page asks for
        self.waiting = False  # for a picture
        self.asked = 0.0  # when it last did, on the monotonic clock
        self.on_ask: Callable[[], None] = lambda: None
        self.closed = False

    def send(self, message: dict) -> None:
        """Can be called from any thread, like the other methods below."""
        self._send(message)

    def send_picture(self, jpeg: bytes, boxes: dict | None = None) -> None:
        """The objects in a picture come right before it. The page draws them."""
        self.waiting = False
        if boxes:
            self._send(boxes)
        self._send(jpeg)

    def close(self) -> None:
        self._send(None)

    def _send(self, item: dict | bytes | None) -> None:
        try:
            self._loop.call_soon_threadsafe(self._put, item)
        except RuntimeError:
            pass  # the server is shutting down

    def _put(self, item: dict | bytes | None) -> None:
        if self._queue.full():
            self._queue.get_nowait()
        self._queue.put_nowait(item)

    async def serve(self, socket: WebSocket) -> None:
        """Run the connection until one side closes it."""
        receiver = asyncio.create_task(self._receive(socket))
        try:
            while True:
                try:
                    item = await asyncio.wait_for(self._queue.get(), PING_SECONDS)
                except TimeoutError:
                    item = {"type": "ping"}
                if item is None:
                    break
                if isinstance(item, bytes):
                    await socket.send_bytes(item)
                else:
                    await socket.send_json(item)
            if not receiver.done():
                await socket.close()
        except WebSocketDisconnect:
            pass
        finally:
            self.closed = True
            receiver.cancel()

    async def _receive(self, socket: WebSocket) -> None:
        try:
            while True:
                size = await socket.receive_text()
                self.width = PICTURE_WIDTH // 2 if size == "small" else PICTURE_WIDTH
                self.asked = time.monotonic()
                self.waiting = True
                self.on_ask()
        except WebSocketDisconnect:
            self._put(None)
