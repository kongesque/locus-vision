"""Saves request bodies to disk while they arrive."""

import asyncio
from pathlib import Path

from fastapi import HTTPException, Request
from starlette.requests import ClientDisconnect

BUFFER_SIZE = 1024 * 1024


async def save_body(request: Request, path: Path, limit: int) -> None:
    """
    Write the body to `path`, without a copy in memory or /tmp.
    Leaves no file behind when the upload is stopped or too large.
    """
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
                    await asyncio.to_thread(f.write, bytes(buffer))
                    buffer.clear()
            f.write(buffer)
        if not size:
            raise HTTPException(status_code=400, detail="The file is empty")
        partial.replace(path)
    except ClientDisconnect:
        raise HTTPException(status_code=400, detail="The upload was stopped")
    finally:
        partial.unlink(missing_ok=True)
