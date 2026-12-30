"""LocusVision API server."""

import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import init_db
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
    yield
    for stop in (livestream_manager.stop_all, job_queue.stop, archiver.stop):
        await asyncio.to_thread(stop)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0-beta.1",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# For browsers that call this server directly instead of through the web app
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# These check the user in each route.
for module in (auth, settings_routes, system):
    app.include_router(module.router)
for module in (video_processing, livestream, cameras, analytics, models):
    app.include_router(module.router, dependencies=[Depends(auth.get_current_user)])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": settings.app_name}


if __name__ == "__main__":
    # The timeout ends open live streams, which would block the shutdown.
    uvicorn.run(app, host=settings.host, port=8000, timeout_graceful_shutdown=1)
