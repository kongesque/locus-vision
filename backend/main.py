"""LocusVision API server."""

import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI

from config import settings
from database import get_db, init_db
from routers import analytics, auth, cameras, livestream, models, system, video_processing
from routers import settings as settings_routes
from services.archiver import archiver
from services.job_queue import job_queue
from services.livestream_manager import livestream_manager

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    job_queue.start()
    archiver.start()
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM cameras WHERE status = 'active'")
        for camera in await cursor.fetchall():
            livestream_manager.get_or_start(dict(camera))
    yield
    for stop in (livestream_manager.stop_all, job_queue.stop, archiver.stop):
        await asyncio.to_thread(stop)


app = FastAPI(
    title="LocusVision",
    version="0.1.0-beta.1",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# These check the user in each route.
for module in (auth, settings_routes, system):
    app.include_router(module.router)
for module in (video_processing, livestream, cameras, analytics, models):
    app.include_router(module.router, dependencies=[Depends(auth.get_current_user)])


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    # The timeout ends open live streams, which would block the shutdown.
    uvicorn.run(app, host=settings.host, port=8000, timeout_graceful_shutdown=1)
