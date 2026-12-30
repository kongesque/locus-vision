"""Sign up, sign in, sessions and sign out."""

import sqlite3
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBearer

from auth import hash_password, hash_token, new_token, verify_password
from database import USER_COLUMNS, get_app_setting, get_db, get_user, has_users
from models import (
    MessageResponse,
    SetupStatusResponse,
    SignupStatusResponse,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_DAYS = 30  # since the last visit
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300

_bearer = HTTPBearer(auto_error=False)
_failed_logins: dict[str, list[float]] = {}


# ── Dependencies ─────────────────────────────────────────────────


def get_token(request: Request, credentials=Depends(_bearer)) -> str | None:
    """From the Authorization header or the cookie of the web app."""
    return credentials.credentials if credentials else request.cookies.get("access_token")


async def get_current_user(token: str | None = Depends(get_token)) -> dict:
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    async with get_db() as db:
        cursor = await db.execute(
            f"SELECT {USER_COLUMNS}, expires_at < datetime('now', ?) AS extend "
            "FROM sessions JOIN users ON users.id = user_id "
            "WHERE token_hash = ? AND expires_at > datetime('now') AND is_active",
            (f"+{SESSION_DAYS - 1} days", hash_token(token)),
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Session expired")
        user = dict(row)
        if user.pop("extend"):
            await db.execute(
                "UPDATE sessions SET expires_at = datetime('now', ?) WHERE token_hash = ?",
                (f"+{SESSION_DAYS} days", hash_token(token)),
            )
            await db.commit()
    return user


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ── Routes ───────────────────────────────────────────────────────


@router.get("/setup-status", response_model=SetupStatusResponse)
async def setup_status():
    """Without users, the web app asks for the first admin account."""
    return {"needs_setup": not await has_users()}


@router.get("/signup-status", response_model=SignupStatusResponse)
async def signup_status():
    return {"allow_signup": await get_app_setting("allow_signup") == "true"}


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserCreate, token: str | None = Depends(get_token)):
    """
    Create an account. The first one is the admin, the others are viewers.
    After the first account this needs an admin, or signup must be enabled.
    """
    first = not await has_users()
    if not first and await get_app_setting("allow_signup") != "true":
        if not token:
            raise HTTPException(status_code=403, detail="Public registration is disabled")
        await require_admin(await get_current_user(token))

    async with get_db() as db:
        try:
            cursor = await db.execute(
                "INSERT INTO users (email, name, password_hash, role) VALUES (?, ?, ?, ?)",
                (
                    data.email,
                    data.name,
                    hash_password(data.password),
                    "admin" if first else "viewer",
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Email already registered")
        await db.commit()
    return await get_user(cursor.lastrowid)


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, request: Request):
    """Start a session. The token goes in the Authorization header or the access_token cookie."""
    # The web server passes on the address of the visitor.
    visitor = request.client.host if request.client else ""
    since = time.monotonic() - LOGIN_WINDOW_SECONDS
    failed = [t for t in _failed_logins.get(visitor, []) if t > since]
    if len(failed) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=429, detail="Too many login attempts. Please try again later."
        )

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, password_hash, is_active FROM users WHERE email = ?", (data.email.strip(),)
        )
        user = await cursor.fetchone()
        if not user or not verify_password(data.password, user["password_hash"]):
            _failed_logins[visitor] = [*failed, time.monotonic()]
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if not user["is_active"]:
            raise HTTPException(status_code=403, detail="Account is deactivated")
        _failed_logins.pop(visitor, None)

        token = new_token()
        await db.execute("DELETE FROM sessions WHERE expires_at <= datetime('now')")
        await db.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) "
            "VALUES (?, ?, datetime('now', ?))",
            (hash_token(token), user["id"], f"+{SESSION_DAYS} days"),
        )
        await db.commit()
    return {"access_token": token}


@router.post("/logout", response_model=MessageResponse)
async def logout(token: str | None = Depends(get_token)):
    """End this session. Other devices stay signed in."""
    async with get_db() as db:
        await db.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token or ""),))
        await db.commit()
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    return user
