"""Own account, user management and app settings."""

import asyncio
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from auth import hash_password, verify_password
from config import settings
from database import USER_COLUMNS, get_app_setting, get_db, get_user, set_app_setting
from models import (
    AccountUpdate,
    AppSettingsResponse,
    AppSettingsUpdate,
    MessageResponse,
    PasswordChange,
    RoleUpdate,
    SessionResponse,
    UserResponse,
)
from routers.auth import get_current_user, require_admin
from services.job_queue import job_queue
from services.livestream_manager import livestream_manager

router = APIRouter(tags=["settings"])


async def _update_user(user_id: int, **values) -> dict:
    """Change columns of a user and return the user."""
    columns = ", ".join(f"{column} = ?" for column in values)
    async with get_db() as db:
        try:
            cursor = await db.execute(
                f"UPDATE users SET {columns}, updated_at = datetime('now') WHERE id = ?",
                (*values.values(), user_id),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Email already in use")
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="User not found")
        await db.commit()
    return await get_user(user_id)


async def _delete_sessions(user_id: int) -> None:
    async with get_db() as db:
        await db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        await db.commit()


async def _delete_user(user_id: int) -> None:
    """Also deletes the sessions of the user."""
    async with get_db() as db:
        cursor = await db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="User not found")
        await db.commit()


# ── Own account ──────────────────────────────────────────────────


@router.put("/api/settings/account", response_model=UserResponse)
async def update_account(data: AccountUpdate, user: dict = Depends(get_current_user)):
    values = data.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(status_code=400, detail="No fields to update")
    return await _update_user(user["id"], **values)


@router.put("/api/settings/password", response_model=MessageResponse)
async def change_password(data: PasswordChange, user: dict = Depends(get_current_user)):
    """Needs the current password. Signs out all devices."""
    async with get_db() as db:
        cursor = await db.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],))
        row = await cursor.fetchone()
    if not row or not verify_password(data.current_password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    await _update_user(user["id"], password_hash=hash_password(data.new_password))
    await _delete_sessions(user["id"])
    return {"message": "Password changed successfully"}


@router.get("/api/settings/sessions", response_model=list[SessionResponse])
async def list_sessions(user: dict = Depends(get_current_user)):
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, created_at, expires_at FROM sessions "
            "WHERE user_id = ? AND expires_at > datetime('now') ORDER BY created_at DESC",
            (user["id"],),
        )
        return [dict(row) for row in await cursor.fetchall()]


@router.delete("/api/settings/sessions", response_model=MessageResponse)
async def revoke_sessions(user: dict = Depends(get_current_user)):
    await _delete_sessions(user["id"])
    return {"message": "All sessions revoked"}


@router.delete("/api/settings/account", response_model=MessageResponse)
async def delete_own_account(user: dict = Depends(get_current_user)):
    await _delete_user(user["id"])
    return {"message": "Account deleted successfully"}


# ── Users (admin only) ───────────────────────────────────────────


@router.get("/api/admin/users", response_model=list[UserResponse], dependencies=[Depends(require_admin)])
async def list_users():
    async with get_db() as db:
        cursor = await db.execute(f"SELECT {USER_COLUMNS} FROM users ORDER BY id")
        return [dict(row) for row in await cursor.fetchall()]


@router.put("/api/admin/users/{user_id}/role", response_model=UserResponse)
async def update_user_role(user_id: int, data: RoleUpdate, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    return await _update_user(user_id, role=data.role)


@router.put("/api/admin/users/{user_id}/active", response_model=UserResponse)
async def toggle_user_active(user_id: int, admin: dict = Depends(require_admin)):
    """Switch between active and deactivated. Deactivating also signs the user out."""
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot deactivate yourself")
    user = await get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user["is_active"]:
        await _delete_sessions(user_id)
    return await _update_user(user_id, is_active=not user["is_active"])


@router.delete("/api/admin/users/{user_id}", response_model=MessageResponse)
async def delete_user(user_id: int, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    await _delete_user(user_id)
    return {"message": "User deleted successfully"}


# ── App settings (admin only) ────────────────────────────────────


@router.get(
    "/api/admin/app-settings", response_model=AppSettingsResponse, dependencies=[Depends(require_admin)]
)
async def get_app_settings():
    return {
        "allow_signup": await get_app_setting("allow_signup") == "true",
        "default_model": await get_app_setting("default_model", "yolo11n"),
    }


@router.put(
    "/api/admin/app-settings", response_model=AppSettingsResponse, dependencies=[Depends(require_admin)]
)
async def update_app_settings(data: AppSettingsUpdate):
    if data.allow_signup is not None:
        await set_app_setting("allow_signup", "true" if data.allow_signup else "false")
    if data.default_model is not None:
        await set_app_setting("default_model", data.default_model)
    return await get_app_settings()


@router.delete("/api/admin/media", response_model=MessageResponse, dependencies=[Depends(require_admin)])
async def delete_all_media():
    """Delete all cameras and videos. Models stay."""
    await asyncio.to_thread(livestream_manager.stop_all)
    await asyncio.to_thread(job_queue.stop)
    try:
        async with get_db() as db:
            for table in ("video_tasks", "cameras", "livestream_events"):
                await db.execute(f"DELETE FROM {table}")
            await db.commit()
        for path in settings.videos_dir.iterdir():
            path.unlink()
    finally:
        job_queue.start()
    return {"message": "All videos and streams have been permanently deleted."}
