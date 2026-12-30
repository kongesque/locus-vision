"""Sign up, sign in, sessions and sign out."""

import sqlite3
import time
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.requests import HTTPConnection

from auth import hash_password, hash_token, new_token, verify_password
from database import USER_COLUMNS, connect, get_app_setting
from models import (
    MessageResponse,
    SetupStatusResponse,
    SignupStatusResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from services.livestream_manager import livestream_manager

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_DAYS = 30  # since the last visit
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300
COOKIE = "locus_session"
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE)]

_failed_logins: dict[str, list[float]] = {}


# ── Dependencies ─────────────────────────────────────────────────


def check_origin(request: HTTPConnection) -> None:
    """Other websites must not change anything with the cookie of a user."""
    origin = request.headers.get("origin")
    # A WebSocket has no method. Other websites must not open one either.
    if request.scope.get("method") in ("GET", "HEAD", "OPTIONS") or not origin:
        return
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if urlsplit(origin).netloc != host:
        raise HTTPException(status_code=403, detail="Request from another website")


def get_current_user(session: SessionCookie = None) -> dict:
    if not session:
        raise HTTPException(status_code=401, detail="Not signed in")
    token_hash = hash_token(session)
    with connect() as conn:
        user = conn.execute(
            f"SELECT {USER_COLUMNS}, expires_at < datetime('now', ?) AS extend "
            "FROM sessions JOIN users ON users.id = user_id "
            "WHERE token_hash = ? AND expires_at > datetime('now') AND is_active",
            (f"+{SESSION_DAYS - 1} days", token_hash),
        ).fetchone()
        if not user:
            raise HTTPException(status_code=401, detail="Session expired")
        if user.pop("extend"):
            conn.execute(
                "UPDATE sessions SET expires_at = datetime('now', ?) WHERE token_hash = ?",
                (f"+{SESSION_DAYS} days", token_hash),
            )
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ── Routes ───────────────────────────────────────────────────────


def _has_users() -> bool:
    with connect() as conn:
        return conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None


@router.get("/setup-status", response_model=SetupStatusResponse)
def setup_status():
    """Without users, the web app asks for the first admin account."""
    return {"needs_setup": not _has_users()}


@router.get("/signup-status", response_model=SignupStatusResponse)
def signup_status():
    return {"allow_signup": get_app_setting("allow_signup") == "true"}


@router.post("/register", response_model=UserResponse, status_code=201)
def register(data: UserCreate, session: SessionCookie = None):
    """
    Create an account. The first one is the admin, the others are viewers.
    After the first account this needs an admin, or signup must be enabled.
    """
    first = not _has_users()
    if not first and get_app_setting("allow_signup") != "true":
        if not session:
            raise HTTPException(status_code=403, detail="Public registration is disabled")
        require_admin(get_current_user(session))

    password_hash = hash_password(data.password)
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if first and conn.execute("SELECT 1 FROM users").fetchone():
            raise HTTPException(status_code=403, detail="There is an admin already")
        try:
            (user,) = conn.execute(
                "INSERT INTO users (email, name, password_hash, role) VALUES (?, ?, ?, ?) "
                f"RETURNING {USER_COLUMNS}",
                (data.email, data.name, password_hash, "admin" if first else "viewer"),
            ).fetchall()
            return user
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Email already registered")


@router.post("/login", response_model=UserResponse)
def login(data: UserLogin, request: Request, response: Response):
    """Start a session and set its cookie."""
    visitor = request.client.host if request.client else ""
    since = time.monotonic() - LOGIN_WINDOW_SECONDS
    failed = [t for t in _failed_logins.get(visitor, []) if t > since]
    if len(failed) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=429, detail="Too many login attempts. Please try again later."
        )
    _failed_logins[visitor] = [*failed, time.monotonic()]  # until the password is right

    with connect() as conn:
        user = conn.execute(
            f"SELECT {USER_COLUMNS}, password_hash FROM users WHERE email = ?",
            (data.email.strip(),),
        ).fetchone()
        if not user:
            hash_password(data.password)  # takes as long as a wrong password
        if not user or not verify_password(data.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if not user["is_active"]:
            raise HTTPException(status_code=403, detail="Account is deactivated")
        _failed_logins.pop(visitor, None)

        token = new_token()
        conn.execute("DELETE FROM sessions WHERE expires_at <= datetime('now')")
        conn.execute(
            "INSERT INTO sessions VALUES (?, ?, datetime('now', ?))",
            (hash_token(token), user["id"], f"+{SESSION_DAYS} days"),
        )
    response.set_cookie(
        COOKIE,
        token,
        max_age=400 * 86400,  # the longest browsers allow, the server ends the session
        httponly=True,
        samesite="strict",
        # A proxy does not always say that the visitor uses HTTPS, but the browser does.
        secure=request.url.scheme == "https"
        or request.headers.get("origin", "").startswith("https:"),
    )
    return user


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response, session: SessionCookie = None):
    """End this session. Other devices stay signed in."""
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(session or ""),))
    livestream_manager.disconnect_viewers()
    response.delete_cookie(COOKIE)
    return {"message": "Signed out"}


@router.get("/me", response_model=UserResponse)
def get_me(user: dict = Depends(get_current_user)):
    return user
