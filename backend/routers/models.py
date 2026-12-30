"""Model list, download, upload and delete."""

import asyncio
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from database import get_app_setting
from routers.auth import require_admin
from services.model_manager import list_models, model_manager
from services.onnx_detector import OnnxDetector, forget_detector, get_detector, model_path

MAX_UPLOAD_SIZE = 500 * 1024 * 1024

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
async def get_models():
    """All models, installed or not, and the default one."""
    return {
        "models": list_models(),
        "default_model": await get_app_setting("default_model"),
    }


@router.get("/downloads", dependencies=[Depends(require_admin)])
async def get_downloads():
    """State of recent downloads by model name."""
    return model_manager.jobs


@router.post("/{model_name}/download", dependencies=[Depends(require_admin)])
async def download_model(model_name: str):
    """Start a download in the background."""
    try:
        return await model_manager.start_download(model_name)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{model_name}/classes")
async def get_classes(model_name: str) -> list[str]:
    """Names of the classes an installed model can find."""
    try:
        detector = await asyncio.to_thread(get_detector, model_name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return [detector.names[i] for i in sorted(detector.names)]


@router.post("/upload", dependencies=[Depends(require_admin)])
async def upload_model(file: UploadFile = File(...)):
    """Save an ONNX model, if the app can read its output."""
    filename = Path(file.filename or "")
    if filename.suffix.lower() != ".onnx":
        raise HTTPException(status_code=400, detail="Only .onnx files are accepted")

    name = re.sub(r"[^A-Za-z0-9_-]", "_", filename.stem).lstrip("-") or "model"
    target = model_path(name)
    if target.exists():
        raise HTTPException(
            status_code=409,
            detail=f"Model '{name}' already exists. Delete it first or rename your file.",
        )

    partial = target.with_suffix(".part")
    try:
        size = 0
        with open(partial, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large. The limit is {MAX_UPLOAD_SIZE // 1024**2} MB",
                    )
                f.write(chunk)
        try:
            detector = await asyncio.to_thread(OnnxDetector, partial)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)

    return {"name": name, "size_mb": round(size / 1e6, 1), "classes": len(detector.names)}


@router.delete("/{model_name}", dependencies=[Depends(require_admin)])
async def delete_model(model_name: str):
    """Delete a model file."""
    try:
        path = model_path(model_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Model '{model_name}' is not installed")
    path.unlink()
    forget_detector(model_name)
    model_manager.jobs.pop(model_name, None)
    return {"message": f"Model '{model_name}' deleted"}
