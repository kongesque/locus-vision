"""Live video sources (network streams and USB cameras) and JPEG pictures."""

import fcntl
import os
import socket
import struct
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np

PORTS = {"rtsp": 554, "rtsps": 322, "http": 80, "https": 443}
NETWORK_SCHEMES = tuple(f"{scheme}://" for scheme in PORTS)
TIMEOUT_MS = 10_000
STALL_SECONDS = 5  # without a picture, from a camera that worked
MAX_AGE_SECONDS = 0.1
FRAME = 0.04  # seconds, about the time between two pictures of a camera
ONE_THREAD_WIDTH = 2560
NEVER = (float("inf"), float("inf"))
PICTURE_WIDTH = 1280  # of a live picture, larger ones are shrunk

# A camera that is off would fill the log with messages from OpenCV and FFmpeg.
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "8")  # fatal errors only
# More threads make resizing a little faster, but need three times the processor time.
cv2.setNumThreads(1)


def shrink(frame: np.ndarray, max_width: int = PICTURE_WIDTH) -> np.ndarray:
    h, w = frame.shape[:2]
    if w <= max_width:
        return frame
    # Linear is faster, but skips pixels when the picture gets much smaller.
    method = cv2.INTER_AREA if w > 2 * max_width else cv2.INTER_LINEAR
    return cv2.resize(frame, (max_width, h * max_width // w), interpolation=method)


def encode_jpeg(frame: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def _open(source, backend=cv2.CAP_ANY, options=()) -> cv2.VideoCapture:
    """
    Open a stream with one decoder thread, which needs 40% less processor time than one
    for each core. Only that is too slow for 4K pictures.
    """
    if not options:
        return cv2.VideoCapture(source, backend)
    capture = cv2.VideoCapture(source, backend, [*options, cv2.CAP_PROP_N_THREADS, 1])
    if capture.get(cv2.CAP_PROP_FRAME_WIDTH) > ONE_THREAD_WIDTH:
        capture.release()
        capture = cv2.VideoCapture(source, backend, options)
    return capture


class LiveCapture:
    """
    Opens and reads a camera in its own thread and only keeps a fresh frame,
    so a slow detector does not fall behind the camera. Shrinks large pictures.
    One thread can `read` for the detector, and one can take a `picture` for the pages.
    """

    def __init__(self, *source):
        """Takes the arguments of cv2.VideoCapture."""
        self.next = 0.0  # when `read` needs the next frame, on the monotonic clock
        self.taken = 0.0  # when the last frame from `read` was taken
        self._frame: tuple[np.ndarray, float] | None = None  # for `read`, with its time
        self._picture_times = NEVER  # the first and the last time for it
        self._picture: tuple[np.ndarray, float] | None = None
        self._changed = threading.Condition()
        self._running = True
        self._wait = 2 * TIMEOUT_MS / 1000 + 1  # opening can take both timeouts
        threading.Thread(target=self._reader, args=source, daemon=True).start()

    def _reader(self, *source) -> None:
        capture = _open(*source)
        taken = 0.0
        while self._running:
            ok = capture.grab()
            # Converting a picture costs as much as decoding it, so skip what nobody needs.
            now = time.monotonic()
            fresh = self._frame is not None and now - taken < MAX_AGE_SECONDS
            for_read = not fresh and now >= self.next - FRAME / 2
            first, last = self._picture_times
            for_picture = now >= (first if for_read else last) - FRAME / 2
            if ok and not (for_read or for_picture):
                continue
            frame = None
            if ok:
                ok, frame = capture.retrieve()
                taken = time.monotonic()
                frame = (shrink(frame), taken) if ok else None
            with self._changed:
                self._running = self._running and ok
                if for_read or self._frame or not ok:
                    self._frame = frame
                if for_picture:
                    self._picture = frame
                    self._picture_times = NEVER
                self._changed.notify_all()
            del frame
        capture.release()

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Wait for a new frame. False when the camera is gone."""
        with self._changed:
            self._changed.wait_for(lambda: self._frame is not None or not self._running, self._wait)
            new, self._frame = self._frame, None
        self._wait = STALL_SECONDS
        if new is None:
            return False, None
        frame, self.taken = new
        return True, frame

    def picture(self, first: float, last: float, until: float) -> tuple[np.ndarray, float] | None:
        """
        A frame with its time, or None when there is none `until` then. It is one that
        `read` gets too, which costs nothing, or its own when none came until `last`.
        """
        with self._changed:
            self._picture, self._picture_times = None, (first, last)
            self._changed.wait_for(
                lambda: self._picture or not self._running, max(until - time.monotonic(), 0)
            )
            picture, self._picture = self._picture, None
            self._picture_times = NEVER
        return picture

    def release(self) -> None:
        """Can be called from any thread, and ends a `read` that waits."""
        with self._changed:
            self._running = False
            self._changed.notify_all()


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


def why_no_picture(source: str) -> str:
    """What to do about a camera that gives no picture. OpenCV does not say what went wrong."""
    if not source.startswith(NETWORK_SCHEMES):
        return "The USB camera gives no picture. Check its cable."
    try:
        address = urlsplit(source)
        port = address.port or PORTS[address.scheme]
        socket.create_connection((address.hostname or "", port), timeout=3).close()
    except (OSError, ValueError):
        return "The camera does not answer. Check its power, its network and its address."
    return (
        "The camera answers, but sends no video. It may still be starting. "
        "If not, check the address, user name and password."
    )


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
