"""Meta + News routes."""

from fastapi import APIRouter, Query, Response

from .. import __version__, queries
from .deps import Db, SeasonParam, cache

router = APIRouter()


@router.get("/healthz", tags=["meta"])
def healthz(db: Db) -> dict:
    db.execute("SELECT 1").fetchone()
    return {"status": "ok", "version": __version__}


@router.get("/api/meta", tags=["meta"])
def meta(db: Db, response: Response, season: SeasonParam = None) -> dict:
    """Seasons, the current season and the teams (with conference) for a season."""
    cache(response, 300)
    season_id = queries.resolve_season_id(db, season)
    seasons = [dict(r) for r in db.execute("SELECT * FROM seasons ORDER BY start_date DESC")]
    for s in seasons:
        s["is_current"] = bool(s["is_current"])
        s["loaded"] = s.pop("loaded_at") is not None
    teams = queries.teams_by_id(db, season_id) if season_id else {}
    if season_id:
        in_season = {
            r["team_id"]
            for r in db.execute(
                "SELECT team_id FROM team_seasons WHERE season_id = ?", (season_id,)
            )
        }
        teams = {k: v for k, v in teams.items() if k in in_season}
    sync = [dict(r) for r in db.execute("SELECT * FROM sync_state ORDER BY job")]
    return {
        "current_season": queries.current_season(db),
        "season_id": season_id,
        "seasons": seasons,
        "teams": sorted(teams.values(), key=lambda t: t["name"]),
        "sync": sync,
    }


@router.get("/api/news", tags=["news"])
def news(
    db: Db,
    response: Response,
    team: int | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict:
    """News feed. No sources are ingested yet, so this is empty until they are."""
    cache(response, 300)
    where, params = "", []
    if team is not None:
        where = "WHERE EXISTS (SELECT 1 FROM json_each(team_ids) WHERE value = ?)"
        params.append(team)
    total = db.execute(f"SELECT COUNT(*) FROM news_articles {where}", params).fetchone()[0]
    rows = db.execute(
        f"SELECT * FROM news_articles {where} ORDER BY published_at DESC LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [dict(r) for r in rows]}
