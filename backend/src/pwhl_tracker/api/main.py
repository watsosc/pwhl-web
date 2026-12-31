"""FastAPI application.

Only health/meta routes exist so far. Tab endpoints (/api/scores, /api/schedule,
/api/stats, /api/standings, /api/news) land once the storage layer is chosen.
"""

from fastapi import FastAPI

from .. import __version__


def create_app() -> FastAPI:
    app = FastAPI(title="PWHL Tracker API", version=__version__)

    @app.get("/healthz", tags=["meta"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
