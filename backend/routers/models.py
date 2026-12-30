"""Model list, download, upload and delete."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from database import get_app_setting
from models import MessageResponse
from routers.auth import require_admin
from services.model_manager import list_models, model_manager
from services.onnx_detector import OnnxDetector, forget_detector, get_detector, model_path
from services.uploads import save_body

MAX_UPLOAD_SIZE = 500 * 1024**2

router = APIRouter(prefix="/api/models", tags=["models"])
admin_only = [Depends(require_admin)]


def _path(model_name: str):
    try:
        return model_path(model_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("")
def get_models():
    """All models, installed or not, and the default one."""
    return {"models": list_models(), "default_model": get_app_setting("default_model")}


@router.get("/downloads", dependencies=admin_only)
def get_downloads():
    """State of recent downloads by model name."""
    return model_manager.jobs


@router.post("/{model_name}/download", dependencies=admin_only)
def download_model(model_name: str):
    """Start a download in the background."""
    try:
        return model_manager.start_download(model_name)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{model_name}/classes")
def get_classes(model_name: str) -> list[str]:
    """Names of the classes an installed model can find."""
    try:
        detector = get_detector(model_name)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return [detector.names[i] for i in sorted(detector.names)]


@router.put("/{model_name}", status_code=201, dependencies=admin_only)
async def upload_model(model_name: str, request: Request):
    """Save the request body as an ONNX model, if the app can read its output."""
    target = _path(model_name)
    if target.exists():
        raise HTTPException(
            status_code=409,
            detail=f"Model '{model_name}' already exists. Delete it first or rename your file.",
        )
    upload = target.with_suffix(".upload.part")
    try:
        await save_body(request, upload, MAX_UPLOAD_SIZE)
        detector = await run_in_threadpool(OnnxDetector, upload)
        size = upload.stat().st_size
        upload.replace(target)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        upload.unlink(missing_ok=True)
    return {"name": model_name, "size_mb": round(size / 1e6, 1), "classes": len(detector.names)}


@router.delete("/{model_name}", response_model=MessageResponse, dependencies=admin_only)
def delete_model(model_name: str):
    path = _path(model_name)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Model '{model_name}' is not installed")
    path.unlink()
    forget_detector(model_name)
    model_manager.jobs.pop(model_name, None)
    return {"message": f"Model '{model_name}' deleted"}
