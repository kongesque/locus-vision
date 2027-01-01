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
WebhookUrl = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=r"^(https?://\S+)?$")
]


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


class UserUpdate(BaseModel):
    role: Literal["admin", "viewer"] | None = None
    is_active: bool | None = None  # others are signed out and cannot sign in


class AppSettingsUpdate(BaseModel):
    allow_signup: bool | None = None
    default_model: str | None = None
    webhook_url: WebhookUrl | None = None  # empty: off


class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: str


class SignupStatusResponse(BaseModel):
    allow_signup: bool


class SetupStatusResponse(BaseModel):
    needs_setup: bool


class MessageResponse(BaseModel):
    message: str


class AppSettingsResponse(BaseModel):
    allow_signup: bool
    default_model: str
    webhook_url: str


# ── Zones, videos and cameras ────────────────────────────────────


class Point(BaseModel):
    """Relative to the picture, 0 to 1."""

    x: float
    y: float


class Zone(BaseModel):
    """An area to count in, or a line to count crossings."""

    id: str
    name: str = ""
    type: Literal["polygon", "line"] = "polygon"
    points: list[Point]
    color: str = "#00ff00"
    classes: list[str] = []  # empty: all
    direction: Literal["both", "in", "out"] = "both"  # lines only, others are alerts
    max_objects: Annotated[int, Field(ge=0)] | None = None  # areas only, more is an alert


class VideoCreate(BaseModel):
    filename: str
    model_name: str | None = None
    fps: Fps = 12
    confidence_threshold: Confidence = 0.25
    small_objects: bool = False
    zones: list[Zone] = []
    classes: list[str] = []


class VideoUpdate(BaseModel):
    name: Name


class VideoResponse(BaseModel):
    id: str
    filename: str
    name: str | None
    status: str  # uploading, pending, processing, completed or failed
    progress: int
    created_at: str
    completed_at: str | None
    duration: str | None
    model_name: str
    fps: int
    confidence_threshold: float
    small_objects: bool
    zones: list[dict]
    classes: list[str]
    zone_counts: dict[str, int]  # by zone ID, for lines "ID:in" and "ID:out"
    error_message: str | None


class CameraCreate(BaseModel):
    name: Name
    url: str | None = None
    device_id: str | None = None
    model_name: str | None = None
    fps: Fps = 15
    confidence_threshold: Confidence = 0.25
    small_objects: bool = False
    status: Literal["draft", "active"] = "draft"
    zones: list[Zone] = []
    classes: list[str] = []


class CameraUpdate(BaseModel):
    name: Name | None = None
    url: str | None = None
    device_id: str | None = None
    model_name: str | None = None
    fps: Fps | None = None
    confidence_threshold: Confidence | None = None
    small_objects: bool | None = None
    status: Literal["draft", "active"] | None = None
    zones: list[Zone] | None = None
    classes: list[str] | None = None


class CameraResponse(BaseModel):
    id: str
    name: str
    url: str | None
    device_id: str | None
    model_name: str
    fps: int
    confidence_threshold: float
    small_objects: bool
    status: str
    zones: list[dict]
    classes: list[str]
    created_at: str


class CheckUpdate(BaseModel):
    """Totals of the same time, by hand and by the app."""

    count: str  # "ID" for areas, "ID:in" and "ID:out" for lines
    by_hand: Annotated[int, Field(ge=0)]
    by_locus: Annotated[int, Field(ge=0)]


class CheckResponse(CheckUpdate):
    time: float
