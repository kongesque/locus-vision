"""Live video sources (network streams and USB cameras) and JPEG pictures."""

import fcntl
import os
import struct
import threading
import time
from pathlib import Path

import cv2
import numpy as np

NETWORK_SCHEMES = ("rtsp://", "rtsps://", "http://", "https://")
TIMEOUT_MS = 10_000
MAX_AGE_SECONDS = 0.1

# A camera that is off would fill the log with messages from OpenCV and FFmpeg.
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "8")  # fatal errors only


def encode_jpeg(frame: np.ndarray, max_width: int = 1280) -> bytes:
    h, w = frame.shape[:2]
    if w > max_width:
        size = (max_width, h * max_width // w)
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


class LiveCapture:
    """
    Opens and reads a camera in its own thread and only keeps a fresh frame,
    so a slow detector does not fall behind the camera.
    """

    def __init__(self, *source):
        """Takes the arguments of cv2.VideoCapture."""
        self._frame: np.ndarray | None = None
        self._changed = threading.Condition()
        self._running = True
        threading.Thread(target=self._reader, args=source, daemon=True).start()

    def _reader(self, *source) -> None:
        capture = cv2.VideoCapture(*source)
        taken = 0.0
        while self._running:
            ok = capture.grab()
            # Converting a picture costs more than decoding it, so skip what nobody needs.
            if ok and self._frame is not None and time.monotonic() - taken < MAX_AGE_SECONDS:
                continue
            frame = None
            if ok:
                ok, frame = capture.retrieve()
                taken = time.monotonic()
            with self._changed:
                self._running = self._running and ok
                self._frame = frame if ok else None
                self._changed.notify()
        capture.release()

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Wait for a new frame. False when the camera is gone."""
        with self._changed:
            self._changed.wait_for(
                lambda: self._frame is not None or not self._running, 2 * TIMEOUT_MS / 1000 + 1
            )
            frame, self._frame = self._frame, None
        return frame is not None, frame

    def release(self) -> None:
        with self._changed:
            self._running = False


def open_capture(source: str) -> LiveCapture:
    """Open a stream URL or a local camera (/dev/video0 or 0). Does not wait for it."""
    if source.startswith(NETWORK_SCHEMES):
        timeouts = [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
            TIMEOUT_MS,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC,
            TIMEOUT_MS,
        ]
        return LiveCapture(source, cv2.CAP_FFMPEG, timeouts)
    if source.isdigit():
        return LiveCapture(int(source))
    if source.startswith("/dev/video"):
        return LiveCapture(source)
    raise ValueError("Use an rtsp:// or http:// address, or a local camera like /dev/video0.")


def list_usb_cameras() -> list[dict[str, str]]:
    """Local cameras that give a picture. Skips the codec devices of a Raspberry Pi."""
    cameras = []
    for device in sorted(Path("/dev").glob("video*"), key=lambda p: (len(p.name), p.name)):
        name = _camera_name(device)
        if name is None:
            continue
        capture = cv2.VideoCapture(str(device))
        works = capture.isOpened() and capture.read()[0]
        capture.release()
        if works:
            cameras.append({"name": name, "device": str(device)})
    return cameras


def _camera_name(device: Path) -> str | None:
    """Name of a V4L2 device, or None if it cannot record video."""
    info = bytearray(104)  # struct v4l2_capability
    try:
        with open(device, "rb", buffering=0) as f:
            fcntl.ioctl(f, 0x80685600, info)  # VIDIOC_QUERYCAP
    except OSError:
        return None
    capabilities = struct.unpack_from("I", info, 88)[0]
    if not capabilities & 0x1:  # V4L2_CAP_VIDEO_CAPTURE
        return None
    return info[16:48].split(b"\0")[0].decode(errors="replace") or device.name
