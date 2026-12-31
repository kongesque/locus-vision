"""Saves request bodies to disk while they arrive."""

import asyncio
import os
import shutil
from pathlib import Path

from fastapi import HTTPException, Request
from starlette.requests import ClientDisconnect

BUFFER_SIZE = 8 * 1024 * 1024
KEEP_FREE_BYTES = 500 * 1024**2  # a full disk would stop the counting


def _write(f, data: bytes) -> None:
    """Not faster than the disk, or cameras that save their counts wait for all of it."""
    f.write(data)
    f.flush()
    os.fsync(f.fileno())


async def save_body(request: Request, path: Path, limit: int) -> None:
    """
    Write the body to `path`, without a copy in memory or /tmp.
    Leaves no file behind when the upload is stopped or too large.
    """
    request.scope["upload"] = True  # see LimitBody
    free = shutil.disk_usage(path.parent).free - KEEP_FREE_BYTES
    if int(request.headers.get("content-length", 0)) > free:
        raise HTTPException(status_code=507, detail="There is not enough space on the disk")
    partial = path.with_name(path.name + ".part")
    size = 0
    buffer = bytearray()
    try:
        with open(partial, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise HTTPException(
                        status_code=413, detail=f"The file is larger than {limit // 1024**2} MB"
                    )
                buffer += chunk
                if len(buffer) >= BUFFER_SIZE:
                    await asyncio.to_thread(_write, f, bytes(buffer))
                    buffer.clear()
            f.write(buffer)
        if not size:
            raise HTTPException(status_code=400, detail="The file is empty")
        partial.replace(path)
    except ClientDisconnect:
        raise HTTPException(status_code=400, detail="The upload was stopped")
    finally:
        partial.unlink(missing_ok=True)
