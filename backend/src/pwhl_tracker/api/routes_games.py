"""Scores tab (+ per-game detail) and Schedule tab routes."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response

from .. import queries
from .deps import DateParam, Db, SeasonParam, Tz, cache, season_or_current

router = APIRouter(prefix="/api")


@router.get("/scores", tags=["scores"])
def scores(db: Db, tz: Tz, response: Response, date: DateParam = None) -> dict:
    """Score cards for one day in the viewer's time zone (default: today).

    Each card carries status-specific extras: live games have period/clock/shots/last goal,
    finals have three stars and goalie decisions, scheduled games link to a preview.
    """
    day = date or datetime.now(tz).date()
    games = queries.scores_for_day(db, day, tz)
    any_live = any(g["status"] == "live" for g in games)
    cache(response, 15 if any_live else 120)
    return {"date": day.isoformat(), "tz": str(tz), "games": games}


@router.get("/scores/calendar", tags=["scores"])
def scores_calendar(db: Db, tz: Tz, response: Response, season: SeasonParam = None) -> dict:
    """Local dates that have games, for the date picker."""
    cache(response, 600)
    season_id = season_or_current(db, season)
    return {"season_id": season_id, "tz": str(tz), "days": queries.calendar(db, season_id, tz)}


@router.get("/games/{game_id}", tags=["scores"])
def game(game_id: int, db: Db, response: Response) -> dict:
    g = queries.game(db, game_id)
    if not g:
        raise HTTPException(404, "game not found")
    cache(response, 15 if g["status"] == "live" else 300)
    return g


@router.get("/games/{game_id}/boxscore", tags=["scores"])
def boxscore(game_id: int, db: Db, response: Response) -> dict:
    g = queries.game(db, game_id)
    if not g:
        raise HTTPException(404, "game not found")
    box = queries.box_score(db, game_id)
    if not box:
        raise HTTPException(404, "no box score yet (game hasn't started?)")
    cache(response, 15 if g["status"] == "live" else 3600)
    return {"game": g, "boxscore": box}


@router.get("/games/{game_id}/plays", tags=["scores"])
def game_plays(
    game_id: int,
    db: Db,
    response: Response,
    after_seq: int | None = Query(None, description="Only events after this sequence number"),
) -> dict:
    g = queries.game(db, game_id)
    if not g:
        raise HTTPException(404, "game not found")
    cache(response, 15 if g["status"] == "live" else 3600)
    events = queries.plays(db, game_id, after_seq)
    return {"game_id": game_id, "status": g["status"], "events": events}


@router.get("/games/{game_id}/live", tags=["scores"])
def game_live(game_id: int, db: Db, response: Response) -> dict:
    """Rink view: strength, active penalties, empty nets, last shot/goal, recent events.

    Clients poll this (and ``/plays?after_seq=``) every ~30s while the game is live.
    """
    view = queries.live_view(db, game_id)
    if not view:
        raise HTTPException(404, "game not found")
    cache(response, 15 if view["game"]["status"] == "live" else 3600)
    return view


@router.get("/games/{game_id}/preview", tags=["scores"])
def game_preview(game_id: int, db: Db, response: Response) -> dict:
    g = queries.game(db, game_id)
    if not g:
        raise HTTPException(404, "game not found")
    preview = queries.preview(db, game_id)
    if not preview:
        raise HTTPException(404, "no preview available for this game")
    cache(response, 1800)
    return {"game": g, **preview}


@router.get("/schedule", tags=["schedule"])
def schedule(
    db: Db,
    tz: Tz,
    response: Response,
    season: SeasonParam = None,
    team: int | None = Query(None, description="Team id"),
    home_away: Literal["home", "away"] | None = None,
    status: Literal["upcoming", "final", "all"] = "upcoming",
    date_from: DateParam = None,
    date_to: DateParam = None,
) -> dict:
    """Games grouped by local date, filterable by team."""
    cache(response, 300)
    season_id = season_or_current(db, season)
    days = queries.schedule(
        db, season_id, tz, team_id=team, home_away=home_away, status=status,
        date_from=date_from, date_to=date_to,
    )  # fmt: skip
    return {"season_id": season_id, "tz": str(tz), "days": days}
