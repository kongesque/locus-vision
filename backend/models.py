"""Request and response bodies."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        pattern=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",
    ),
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Password = Annotated[str, StringConstraints(min_length=8)]
Fps = Annotated[int, Field(ge=1, le=60)]
Confidence = Annotated[float, Field(gt=0, lt=1)]


# ── Users and settings ───────────────────────────────────────────


class UserCreate(BaseModel):
    email: Email
    name: Name
    password: Password


class UserLogin(BaseModel):
    email: str
    password: str


class AccountUpdate(BaseModel):
    name: Name | None = None
    email: Email | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: Password


class RoleUpdate(BaseModel):
    role: Literal["admin", "viewer"]


class AppSettingsUpdate(BaseModel):
    allow_signup: bool | None = None
    default_model: str | None = None


class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SignupStatusResponse(BaseModel):
    allow_signup: bool


class SetupStatusResponse(BaseModel):
    needs_setup: bool


class MessageResponse(BaseModel):
    message: str


class AppSettingsResponse(BaseModel):
    allow_signup: bool
    default_model: str


# ── Videos and cameras ───────────────────────────────────────────


class VideoTask(BaseModel):
    id: str
    filename: str
    name: str | None = None
    status: str
    progress: int = 0
    created_at: str
    completed_at: str | None = None
    duration: str | None = None
    format: str | None = None
    model_name: str | None = None
    fps: int | None = None
    confidence_threshold: float | None = None
    total_count: int | None = None
    zone_counts: str | None = None
    zones: str | None = None
    classes: str | None = None
    error_message: str | None = None


class VideoTaskUpdate(BaseModel):
    name: str | None = None


class CameraCreate(BaseModel):
    id: str | None = None
    name: Name
    type: str = "rtsp"
    url: str | None = None
    device_id: str | None = None
    model_name: str | None = None
    fps: Fps = 10
    confidence_threshold: Confidence = 0.25
    zones: str | None = None
    classes: str | None = None


class CameraUpdate(BaseModel):
    name: Name | None = None
    type: str | None = None
    url: str | None = None
    device_id: str | None = None
    model_name: str | None = None
    fps: Fps | None = None
    confidence_threshold: Confidence | None = None
    status: Literal["draft", "active"] | None = None
    zones: str | None = None
    classes: str | None = None


class CameraResponse(BaseModel):
    id: str
    name: str
    type: str
    url: str | None = None
    device_id: str | None = None
    model_name: str
    fps: int
    confidence_threshold: float = 0.25
    status: str
    zones: str | None = None
    classes: str | None = None
    created_at: str
    updated_at: str | None = None
