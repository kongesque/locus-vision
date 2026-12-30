"""Own account, user management and app settings."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from auth import hash_password, verify_password
from config import settings
from database import USER_COLUMNS, connect, get_app_setting, set_app_setting, update
from models import (
    AccountUpdate,
    AppSettingsResponse,
    AppSettingsUpdate,
    MessageResponse,
    PasswordChange,
    UserResponse,
    UserUpdate,
)
from routers.auth import get_current_user, require_admin
from services import history, zone_limits
from services.job_queue import job_queue
from services.livestream_manager import livestream_manager

router = APIRouter(tags=["settings"])
admin_only = [Depends(require_admin)]


def _update_user(user_id: int, sign_out: bool = False, **values) -> dict:
    with connect() as conn:
        try:
            found = update(conn, "users", user_id, values)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Email already in use")
        if not found:
            raise HTTPException(status_code=404, detail="User not found")
        if sign_out:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        user = conn.execute(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?", (user_id,)).fetchone()
    if sign_out:
        livestream_manager.disconnect_viewers()
    return user


def _delete_user(user_id: int) -> None:
    """Also deletes the sessions of the user."""
    with connect() as conn:
        if not conn.execute("DELETE FROM users WHERE id = ?", (user_id,)).rowcount:
            raise HTTPException(status_code=404, detail="User not found")
        # Without an admin, the next visitor would become one.
        if not conn.execute("SELECT 1 FROM users WHERE role = 'admin' AND is_active").fetchone():
            raise HTTPException(status_code=400, detail="The last admin cannot be deleted")
    livestream_manager.disconnect_viewers()


# ── Own account ──────────────────────────────────────────────────


@router.put("/api/settings/account", response_model=UserResponse)
def update_account(data: AccountUpdate, user: dict = Depends(get_current_user)):
    values = data.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(status_code=400, detail="No fields to update")
    return _update_user(user["id"], **values)


@router.put("/api/settings/password", response_model=MessageResponse)
def change_password(data: PasswordChange, user: dict = Depends(get_current_user)):
    """Needs the current password. Signs out all devices."""
    with connect() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
    if not verify_password(data.current_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    _update_user(user["id"], sign_out=True, password_hash=hash_password(data.new_password))
    return {"message": "Password changed"}


@router.delete("/api/settings/sessions", response_model=MessageResponse)
def sign_out_everywhere(user: dict = Depends(get_current_user)):
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    livestream_manager.disconnect_viewers()
    return {"message": "All sessions ended"}


@router.delete("/api/settings/account", response_model=MessageResponse)
def delete_own_account(user: dict = Depends(get_current_user)):
    _delete_user(user["id"])
    return {"message": "Account deleted"}


# ── Users (admin only) ───────────────────────────────────────────


@router.get("/api/admin/users", response_model=list[UserResponse], dependencies=admin_only)
def list_users():
    with connect() as conn:
        return conn.execute(f"SELECT {USER_COLUMNS} FROM users ORDER BY id").fetchall()


@router.put("/api/admin/users/{user_id}", response_model=UserResponse)
def update_user(user_id: int, data: UserUpdate, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot change your own access")
    values = data.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(status_code=400, detail="No fields to update")
    return _update_user(user_id, sign_out=data.is_active is False, **values)


@router.delete("/api/admin/users/{user_id}", response_model=MessageResponse)
def delete_user(user_id: int, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    _delete_user(user_id)
    return {"message": "User deleted"}


# ── App settings (admin only) ────────────────────────────────────


@router.get("/api/admin/app-settings", response_model=AppSettingsResponse, dependencies=admin_only)
def get_app_settings():
    return {
        "allow_signup": get_app_setting("allow_signup") == "true",
        "default_model": get_app_setting("default_model"),
        "webhook_url": get_app_setting("webhook_url"),
    }


@router.put("/api/admin/app-settings", response_model=AppSettingsResponse, dependencies=admin_only)
def update_app_settings(data: AppSettingsUpdate):
    if data.allow_signup is not None:
        set_app_setting("allow_signup", "true" if data.allow_signup else "false")
    if data.default_model is not None:
        set_app_setting("default_model", data.default_model)
    if data.webhook_url is not None:
        set_app_setting("webhook_url", data.webhook_url)
    return get_app_settings()


@router.post("/api/admin/webhook/test", response_model=MessageResponse, dependencies=admin_only)
def send_test_message():
    """Send a message to the webhook address, to see if it works."""
    url = get_app_setting("webhook_url")
    if not url:
        raise HTTPException(status_code=400, detail="There is no address")
    try:
        zone_limits.post(url, {"text": "Test from Locus Vision", "test": True})
    except OSError as e:
        raise HTTPException(status_code=502, detail=f"The address did not take the test: {e}")
    return {"message": "Test sent"}


@router.delete("/api/admin/media", response_model=MessageResponse, dependencies=admin_only)
def delete_all_media():
    """Delete all cameras, videos and what the cameras saw. Models stay."""
    livestream_manager.stop_all()
    job_queue.stop()
    try:
        with connect() as conn:
            for table in ("video_tasks", "cameras", *history.TABLES):
                conn.execute(f"DELETE FROM {table}")
        for path in settings.videos_dir.iterdir():
            path.unlink()
    finally:
        job_queue.start()
    return {"message": "All cameras and videos deleted"}
