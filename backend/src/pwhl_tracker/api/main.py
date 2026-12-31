"""FastAPI application: wires the routes, the feed client, the DB and the sync worker."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from .. import __version__
from ..config import Settings, get_settings
from ..db import open_db
from ..feed import HockeyTechClient
from ..worker import Worker
from . import routes_games, routes_meta, routes_stats

log = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None, *, feed: HockeyTechClient | None = None
) -> FastAPI:
    settings = settings or get_settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        open_db(settings.database_path).close()  # apply migrations up front
        client = feed or HockeyTechClient(settings)
        app.state.settings = settings
        app.state.feed = client
        worker_task = None
        worker = None
        if settings.run_worker:
            worker = Worker(open_db(settings.database_path), client, settings)
            worker_task = asyncio.create_task(worker.run_forever(), name="sync-worker")
        try:
            yield
        finally:
            if worker and worker_task:
                worker.stop()
                with contextlib.suppress(asyncio.CancelledError, TimeoutError):
                    await asyncio.wait_for(worker_task, timeout=10)
                worker.conn.close()
            if feed is None:
                await client.aclose()

    app = FastAPI(
        title="PWHL Tracker API",
        version=__version__,
        lifespan=lifespan,
        description="Scores, schedule, stats, standings and player pages for the PWHL.",
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET"],
        allow_headers=["*"],
    )  # fmt: skip
    app.include_router(routes_meta.router)
    app.include_router(routes_games.router)
    app.include_router(routes_stats.router)
    return app


def _configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


_configure_logging()
app = create_app()
