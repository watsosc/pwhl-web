"""Stats tab, Standings tab and player page routes."""

import logging
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response

from .. import queries, store
from ..db import utcnow
from ..feed import FeedError
from .deps import AppSettings, DateParam, Db, Feed, SeasonParam, Tz, cache, season_or_current

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

Order = Literal["asc", "desc"] | None
HomeAway = Literal["home", "away"] | None


@router.get("/standings", tags=["standings"])
def standings(db: Db, settings: AppSettings, response: Response, season: SeasonParam = None):
    """Standings by conference with clinch markers and playoff-position flags."""
    cache(response, 120)
    season_id = season_or_current(db, season)
    return queries.standings(db, season_id, settings.playoff_spots_per_group)


@router.get("/stats/skaters", tags=["stats"])
def skater_stats(
    db: Db,
    tz: Tz,
    response: Response,
    season: SeasonParam = None,
    team: int | None = Query(None, description="Team id"),
    position: Literal["F", "D", "C", "LW", "RW"] | None = None,
    rookies: bool = False,
    active: bool = False,
    min_games: int = Query(0, ge=0),
    sort: str = "points",
    order: Order = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    home_away: HomeAway = None,
    opponent: int | None = Query(None, description="Opponent team id (split)"),
    date_from: DateParam = None,
    date_to: DateParam = None,
    last_n: int | None = Query(None, ge=1, le=100, description="Last N games (split)"),
):
    """Season skater stats. Any split parameter switches to box-score aggregation."""
    cache(response, 120)
    season_id = season_or_current(db, season)
    return {"season_id": season_id} | queries.skater_stats(
        db, season_id, tz, team_id=team, position=position, rookies=rookies,
        active_only=active, min_games=min_games, sort=sort, order=order, limit=limit,
        offset=offset, home_away=home_away, opponent_id=opponent, date_from=date_from,
        date_to=date_to, last_n=last_n,
    )  # fmt: skip


@router.get("/stats/goalies", tags=["stats"])
def goalie_stats(
    db: Db,
    tz: Tz,
    response: Response,
    season: SeasonParam = None,
    team: int | None = Query(None, description="Team id"),
    rookies: bool = False,
    active: bool = False,
    min_games: int = Query(0, ge=0),
    sort: str = "save_pct",
    order: Order = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    home_away: HomeAway = None,
    opponent: int | None = Query(None, description="Opponent team id (split)"),
    date_from: DateParam = None,
    date_to: DateParam = None,
    last_n: int | None = Query(None, ge=1, le=100, description="Last N games (split)"),
):
    """Season goalie stats. Any split parameter switches to box-score aggregation."""
    cache(response, 120)
    season_id = season_or_current(db, season)
    return {"season_id": season_id} | queries.goalie_stats(
        db, season_id, tz, team_id=team, rookies=rookies, active_only=active,
        min_games=min_games, sort=sort, order=order, limit=limit, offset=offset,
        home_away=home_away, opponent_id=opponent, date_from=date_from, date_to=date_to,
        last_n=last_n,
    )  # fmt: skip


async def _profile(db, feed, settings, player_id: int, season_id: int) -> dict:
    """Cached player profile, refreshed from the feed when missing or stale."""
    cached = queries.cached_profile(db, player_id, season_id)
    ttl = timedelta(seconds=settings.player_profile_ttl_seconds)
    if cached and utcnow() - cached[1] < ttl:
        return cached[0]
    try:
        profile = await feed.get_player_profile(player_id, season_id)
    except FeedError as exc:
        if cached:
            log.warning("serving stale profile for %s: %s", player_id, exc)
            return cached[0]
        raise HTTPException(404, "player not found") from exc
    store.save_player_profile(db, profile, season_id)
    return profile.model_dump(mode="json")


async def _played_profile(db, feed, settings, player_id: int, season_id: int) -> dict:
    profile = await _profile(db, feed, settings, player_id, season_id)
    return queries.drop_unplayed_games(db, profile)


@router.get("/players/{player_id}", tags=["players"])
async def player_summary(
    player_id: int, db: Db, feed: Feed, settings: AppSettings, response: Response,
    season: SeasonParam = None,
):  # fmt: skip
    """Player page "Summary": bio, latest season, career totals, last 5 games, award count."""
    cache(response, 300)
    season_id = season_or_current(db, season)
    profile = await _played_profile(db, feed, settings, player_id, season_id)
    line = queries.player_season_line(db, player_id, season_id)
    awards = queries.player_awards(db, player_id)
    return queries.player_summary(profile, line, awards)


@router.get("/players/{player_id}/stats", tags=["players"])
async def player_stats(
    player_id: int, db: Db, feed: Feed, settings: AppSettings, response: Response,
    season: SeasonParam = None,
):  # fmt: skip
    """Player page "Stats": career by season (regular + playoffs) and a season's game log."""
    cache(response, 300)
    season_id = season_or_current(db, season)
    profile = await _played_profile(db, feed, settings, player_id, season_id)
    return queries.player_stats(profile)


@router.get("/players/{player_id}/awards", tags=["players"])
def player_awards(player_id: int, db: Db, response: Response) -> dict:
    """Player page "Awards" (from thepwhl.com/en/awards; winners and finalists)."""
    cache(response, 3600)
    return {"player_id": player_id, "awards": queries.player_awards(db, player_id)}
