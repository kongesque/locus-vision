"""LocusVision: one server for the web app and its API."""

import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from config import BASE_DIR, VERSION, settings
from database import connect, init_db
from routers import analytics, auth, cameras, livestream, models, system, videos
from routers import settings as settings_routes
from services import history
from services.job_queue import job_queue
from services.livestream_manager import livestream_manager
from services.model_manager import model_manager

MAX_BODY_BYTES = 1024**2  # uploads have their own limit
WEB_APP = BASE_DIR.parent / "build"  # made by "pnpm build"

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logger = logging.getLogger(__name__)


async def _delete_old_history() -> None:
    while True:
        try:
            await asyncio.to_thread(history.delete_old)
        except Exception:
            logger.exception("Could not delete old events")
        await asyncio.sleep(86400)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for folder in (settings.models_dir, settings.videos_dir):
        for path in folder.glob("*.part"):
            path.unlink()  # left behind when the app was stopped
    model_manager.install_first()
    job_queue.start()
    with connect() as conn:
        active = conn.execute("SELECT * FROM cameras WHERE status = 'active'").fetchall()
    for camera in active:
        livestream_manager.get_or_start(camera)
    cleaner = asyncio.create_task(_delete_old_history())
    yield
    cleaner.cancel()
    await asyncio.to_thread(livestream_manager.stop_all)
    await asyncio.to_thread(job_queue.stop)


class WebApp(StaticFiles):
    """The built web app. Its pages have no files of their own and get index.html."""

    async def get_response(self, path: str, scope):
        try:
            response = await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code != 404 or path.startswith(("api/", "_app/")):
                raise
            response = await super().get_response("index.html", scope)
        # The names of these files change with their content.
        keep = path.startswith("_app/immutable/")
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if keep else "no-cache"
        )
        response.headers["X-Frame-Options"] = "DENY"  # not inside of other websites
        return response


class LimitBody:
    """Stops large requests. FastAPI reads them into memory, before it checks the user."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        size = 0

        async def limited():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > MAX_BODY_BYTES and "upload" not in scope:
                raise HTTPException(status_code=413, detail="The request is too large")
            return message

        await self.app(scope, limited, send)


app = FastAPI(
    title="LocusVision",
    version=VERSION,
    lifespan=lifespan,
    dependencies=[Depends(auth.check_origin)],
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(LimitBody)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


# These check the user in each route.
for module in (auth, settings_routes, system):
    app.include_router(module.router)
for module in (videos, livestream, cameras, analytics, models):
    app.include_router(module.router, dependencies=[Depends(auth.get_current_user)])
if WEB_APP.exists():
    app.mount("/", WebApp(directory=WEB_APP, html=True))


if __name__ == "__main__":
    logger.info("Open http://localhost:%s", settings.port)
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        # Spares the SD card, and camera addresses in the log could have a password.
        access_log=False,
        log_level="warning",
        ws_per_message_deflate=False,  # JPEG pictures do not get smaller
        timeout_graceful_shutdown=1,  # open live streams would block the shutdown
    )
