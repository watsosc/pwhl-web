"""Shared FastAPI dependencies and helpers."""

import sqlite3
from collections.abc import Iterator
from datetime import date
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, HTTPException, Query, Request, Response

from .. import queries
from ..config import Settings
from ..db import connect
from ..feed import HockeyTechClient

DEFAULT_TZ = "America/Toronto"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """A connection per request; SQLite connections are cheap and WAL allows concurrent reads."""
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


def get_feed(request: Request) -> HockeyTechClient:
    return request.app.state.feed


def get_tz(
    tz: Annotated[
        str, Query(description="Viewer's IANA time zone, used to define a 'day'")
    ] = DEFAULT_TZ,
) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(400, f"unknown time zone {tz!r}") from exc


def season_or_current(db: sqlite3.Connection, season: int | None) -> int:
    season_id = queries.resolve_season_id(db, season)
    if season_id is None:
        raise HTTPException(503, "no season data loaded yet")
    return season_id


def cache(response: Response, seconds: int) -> None:
    response.headers["Cache-Control"] = f"public, max-age={seconds}"


Db = Annotated[sqlite3.Connection, Depends(get_db)]
Tz = Annotated[ZoneInfo, Depends(get_tz)]
Feed = Annotated[HockeyTechClient, Depends(get_feed)]
AppSettings = Annotated[Settings, Depends(get_settings)]
SeasonParam = Annotated[int | None, Query(description="Season id; defaults to current")]
DateParam = Annotated[date | None, Query(description="YYYY-MM-DD in the viewer's time zone")]
