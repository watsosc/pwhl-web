"""Read path: SQL queries that shape responses for the API.

Functions take an open connection and return plain dicts/lists ready for JSON.
"""

import sqlite3
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from .db import iso, loads
from .live import compute_live_state

# -- shared -----------------------------------------------------------------------------


def current_season(conn: sqlite3.Connection) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM seasons WHERE is_current = 1").fetchone()
    return dict(row) if row else None


def resolve_season_id(conn: sqlite3.Connection, season_id: int | None) -> int | None:
    if season_id is not None:
        return season_id
    season = current_season(conn)
    return season["id"] if season else None


def season_kind(conn: sqlite3.Connection, season_id: int) -> str | None:
    row = conn.execute("SELECT kind FROM seasons WHERE id = ?", (season_id,)).fetchone()
    return row["kind"] if row else None


def teams_by_id(conn: sqlite3.Connection, season_id: int | None = None) -> dict[int, dict]:
    rows = conn.execute(
        """SELECT t.*, ts.conference_id, ts.conference_name FROM teams t
           LEFT JOIN team_seasons ts ON ts.team_id = t.id AND ts.season_id = ?""",
        (season_id,),
    ).fetchall()
    return {
        r["id"]: {
            "id": r["id"],
            "code": r["code"],
            "name": r["name"],
            "city": r["city"],
            "nickname": r["nickname"],
            "logo_url": r["logo_url"],
            "conference": r["conference_name"],
        }
        for r in rows
    }


def player_names(conn: sqlite3.Connection, ids: set[int]) -> dict[int, dict]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT id, first_name, last_name, jersey, position FROM players WHERE id IN ({marks})",
        tuple(ids),
    ).fetchall()
    return {r["id"]: dict(r) for r in rows}


def local_day_bounds(day: date, tz: ZoneInfo) -> tuple[str, str]:
    """UTC ISO bounds [start, end) of a calendar day in the viewer's time zone."""
    start = datetime.combine(day, time.min, tzinfo=tz)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    return iso(start), iso(end)


def _record(row: sqlite3.Row | dict | None) -> dict | None:
    if not row:
        return None
    rw, otw = row["regulation_wins"], row["non_regulation_wins"]
    otl, rl = row["non_regulation_losses"], row["regulation_losses"]
    return {
        "regulation_wins": rw,
        "non_regulation_wins": otw,
        "non_regulation_losses": otl,
        "regulation_losses": rl,
        "points": row["points"],
        # The PWHL's own record format: RW-OTW-OTL-RL
        "display": f"{rw}-{otw}-{otl}-{rl}",
    }


def _records(conn: sqlite3.Connection, season_ids: set[int]) -> dict[tuple[int, int], dict]:
    if not season_ids:
        return {}
    marks = ",".join("?" * len(season_ids))
    rows = conn.execute(
        f"SELECT * FROM standings WHERE season_id IN ({marks})", tuple(season_ids)
    ).fetchall()
    return {(r["season_id"], r["team_id"]): _record(r) for r in rows}


# -- games / scores ---------------------------------------------------------------------


def _final_type(g: sqlite3.Row) -> str | None:
    if g["status"] != "final":
        return None
    if g["shootout"]:
        return "SO"
    if g["overtime"]:
        return "OT"
    return "REG"


def _game_summary(
    g: sqlite3.Row, teams: dict[int, dict], records: dict[tuple[int, int], dict]
) -> dict[str, Any]:
    def side(team_id: int, score: int | None) -> dict:
        return {
            "team": teams.get(team_id, {"id": team_id}),
            "score": score,
            "record": records.get((g["season_id"], team_id)),
        }

    started = g["status"] in ("live", "final")
    return {
        "id": g["id"],
        "season_id": g["season_id"],
        "start_time": g["start_time"],
        "time_tbd": bool(g["time_tbd"]),
        "status": g["status"],
        "status_text": g["status_text"],
        "final_type": _final_type(g),
        # False during the ~10-30 min "Unofficial Final" after the horn, while stats can
        # still change; None for games that aren't final.
        "official": g["status_code"] == 4 if g["status"] == "final" else None,
        "period": g["period"] if started else None,
        "period_label": g["period_label"] if started else None,
        "clock_seconds": g["clock_seconds"] if g["status"] == "live" else None,
        "intermission": bool(g["intermission"]) if g["status"] == "live" else False,
        "venue": g["venue"],
        "broadcasters": loads(g["broadcasters"]) or [],
        "home": side(g["home_team_id"], g["home_score"]),
        "away": side(g["away_team_id"], g["away_score"]),
    }


def _card_extras(conn: sqlite3.Connection, g: sqlite3.Row) -> dict[str, Any]:
    """Status-specific extras for score cards: shots + last goal (live), stars + goalie
    decisions (final), nothing extra for scheduled games (the card links to the preview)."""
    if g["status"] not in ("live", "final"):
        return {}
    box_row = conn.execute(
        "SELECT payload FROM game_boxscores WHERE game_id = ?", (g["id"],)
    ).fetchone()
    box = loads(box_row["payload"]) if box_row else None
    extras: dict[str, Any] = {}
    if box:
        extras["shots"] = {"home": box["home"]["shots"], "away": box["away"]["shots"]}
        extras["three_stars"] = box.get("three_stars") or []
        goals = box.get("goals") or []
        extras["last_goal"] = goals[-1] if goals else None
    if g["status"] == "final":
        decisions = conn.execute(
            """SELECT gg.player_id, gg.team_id, gg.decision, gg.saves, gg.shots_against,
                      p.first_name, p.last_name
               FROM goalie_game_stats gg LEFT JOIN players p ON p.id = gg.player_id
               WHERE gg.game_id = ? AND gg.decision IS NOT NULL""",
            (g["id"],),
        ).fetchall()
        extras["goalie_decisions"] = [dict(r) for r in decisions]
    return extras


def scores_for_day(conn: sqlite3.Connection, day: date, tz: ZoneInfo) -> list[dict[str, Any]]:
    start, end = local_day_bounds(day, tz)
    games = conn.execute(
        """SELECT * FROM games WHERE start_time >= ? AND start_time < ?
           ORDER BY start_time, id""",
        (start, end),
    ).fetchall()
    season_ids = {g["season_id"] for g in games}
    teams: dict[int, dict] = {}
    for sid in season_ids:
        teams |= teams_by_id(conn, sid)
    records = _records(conn, season_ids)
    out = []
    for g in games:
        card = _game_summary(g, teams, records)
        card |= _card_extras(conn, g)
        card["has_preview"] = g["status"] == "scheduled"
        out.append(card)
    return out


def calendar(conn: sqlite3.Connection, season_id: int, tz: ZoneInfo) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT start_time, status FROM games WHERE season_id = ? AND start_time IS NOT NULL",
        (season_id,),
    ).fetchall()
    days: dict[str, dict] = {}
    for r in rows:
        local = datetime.fromisoformat(r["start_time"]).astimezone(tz).date().isoformat()
        entry = days.setdefault(local, {"date": local, "games": 0, "live": 0, "final": 0})
        entry["games"] += 1
        if r["status"] in ("live", "final"):
            entry[r["status"]] += 1
    return sorted(days.values(), key=lambda d: d["date"])


def schedule(
    conn: sqlite3.Connection,
    season_id: int,
    tz: ZoneInfo,
    *,
    team_id: int | None = None,
    home_away: str | None = None,
    status: str = "upcoming",
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[dict[str, Any]]:
    """Games grouped by local date."""
    where, params = ["season_id = ?"], [season_id]
    if team_id is not None:
        if home_away == "home":
            where.append("home_team_id = ?")
            params.append(team_id)
        elif home_away == "away":
            where.append("away_team_id = ?")
            params.append(team_id)
        else:
            where.append("(home_team_id = ? OR away_team_id = ?)")
            params += [team_id, team_id]
    if status == "upcoming":
        where.append("status != 'final'")
    elif status == "final":
        where.append("status = 'final'")
    if date_from:
        where.append("start_time >= ?")
        params.append(local_day_bounds(date_from, tz)[0])
    if date_to:
        where.append("start_time < ?")
        params.append(local_day_bounds(date_to, tz)[1])
    games = conn.execute(
        f"SELECT * FROM games WHERE {' AND '.join(where)} ORDER BY start_time, id", params
    ).fetchall()
    teams = teams_by_id(conn, season_id)
    records = _records(conn, {season_id})
    days: dict[str, list] = {}
    for g in games:
        local = (
            datetime.fromisoformat(g["start_time"]).astimezone(tz).date().isoformat()
            if g["start_time"]
            else "TBD"
        )
        days.setdefault(local, []).append(_game_summary(g, teams, records))
    return [{"date": d, "games": gs} for d, gs in days.items()]


def game(conn: sqlite3.Connection, game_id: int) -> dict[str, Any] | None:
    g = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if not g:
        return None
    teams = teams_by_id(conn, g["season_id"])
    summary = _game_summary(g, teams, _records(conn, {g["season_id"]}))
    summary["attendance"] = g["attendance"]
    summary["detail_synced_at"] = g["detail_synced_at"]
    return summary


def box_score(conn: sqlite3.Connection, game_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT payload, fetched_at FROM game_boxscores WHERE game_id = ?", (game_id,)
    ).fetchone()
    if not row:
        return None
    box = loads(row["payload"])
    box["fetched_at"] = row["fetched_at"]
    return box


def _event_dict(r: sqlite3.Row) -> dict[str, Any]:
    e = dict(r)
    e["details"] = loads(e["details"]) or {}
    e.pop("game_id", None)
    return e


def plays(
    conn: sqlite3.Connection, game_id: int, after_seq: int | None = None
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM game_events WHERE game_id = ? AND seq > ? ORDER BY seq",
        (game_id, -1 if after_seq is None else after_seq),
    ).fetchall()
    events = [_event_dict(r) for r in rows]
    ids = {e[k] for e in events for k in ("player_id", "secondary_player_id", "goalie_id") if e[k]}
    ids |= {a for e in events for a in e["details"].get("assist_ids") or []}
    names = player_names(conn, ids)
    for e in events:
        e["players"] = {
            k: names.get(e[k])
            for k in ("player_id", "secondary_player_id", "goalie_id")
            if e[k] in names
        }
        if e["type"] == "goal":
            e["players"]["assists"] = [
                names[a] for a in e["details"].get("assist_ids") or [] if a in names
            ]
    return events


def live_view(conn: sqlite3.Connection, game_id: int, recent: int = 50) -> dict[str, Any] | None:
    """Everything the rink view needs on first load."""
    header = game(conn, game_id)
    if not header:
        return None
    g = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    events = plays(conn, game_id)
    state = compute_live_state(
        events,
        home_team_id=g["home_team_id"],
        away_team_id=g["away_team_id"],
        period=g["period"] if g["status"] == "live" else None,
        clock_remaining=g["clock_seconds"] if g["status"] == "live" else None,
        playoffs=season_kind(conn, g["season_id"]) == "playoff",
        final=g["status"] == "final",
    )
    names = player_names(conn, {p["player_id"] for p in state.active_penalties})
    for p in state.active_penalties:
        p["player"] = names.get(p["player_id"])
    box = box_score(conn, game_id)
    return {
        "game": header,
        "shots": {"home": box["home"]["shots"], "away": box["away"]["shots"]} if box else None,
        "strength": state.strength,
        "home_skaters": state.home_skaters,
        "away_skaters": state.away_skaters,
        "power_play_team_id": state.power_play_team(g["home_team_id"], g["away_team_id"]),
        "empty_net": {"home": state.home_empty_net, "away": state.away_empty_net},
        "active_penalties": state.active_penalties,
        "last_shot": state.last_shot,
        "last_goal": state.last_goal,
        "recent_events": events[-recent:],
        "last_seq": events[-1]["seq"] if events else None,
        "rink": {
            "width": 600,
            "height": 300,
            "orientation": "home attacks toward x=0, away toward x=600, every period",
        },
    }


def preview(conn: sqlite3.Connection, game_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT payload, fetched_at FROM game_previews WHERE game_id = ?", (game_id,)
    ).fetchone()
    if not row:
        return None
    return {"fetched_at": row["fetched_at"], "preview": loads(row["payload"])}


# -- standings --------------------------------------------------------------------------


def standings(
    conn: sqlite3.Connection, season_id: int, playoff_spots_per_group: int
) -> dict[str, Any]:
    rows = conn.execute(
        """SELECT s.*, ts.conference_name FROM standings s
           LEFT JOIN team_seasons ts ON ts.team_id = s.team_id AND ts.season_id = s.season_id
           WHERE s.season_id = ? ORDER BY s.group_index, s.rank""",
        (season_id,),
    ).fetchall()
    teams = teams_by_id(conn, season_id)
    groups: dict[int, dict] = {}
    for r in rows:
        group = groups.setdefault(
            r["group_index"],
            {"name": r["conference_name"] or "PWHL", "teams": []},
        )
        in_spot = (r["rank"] or 99) <= playoff_spots_per_group
        group["teams"].append(
            {
                "rank": r["rank"],
                "overall_rank": r["overall_rank"],
                "team": teams.get(r["team_id"], {"id": r["team_id"]}),
                "games_played": r["games_played"],
                "wins": r["regulation_wins"] + r["non_regulation_wins"],
                "losses": r["regulation_losses"] + r["non_regulation_losses"],
                "regulation_wins": r["regulation_wins"],
                "ot_wins": r["ot_wins"],
                "shootout_wins": r["shootout_wins"],
                "regulation_losses": r["regulation_losses"],
                "ot_losses": r["ot_losses"],
                "shootout_losses": r["shootout_losses"],
                "points": r["points"],
                "points_pct": r["points_pct"],
                "goals_for": r["goals_for"],
                "goals_against": r["goals_against"],
                "goal_differential": r["goals_for"] - r["goals_against"],
                "streak": r["streak"],
                "games_remaining": r["games_remaining"],
                "power_play_pct": r["power_play_pct"],
                "penalty_kill_pct": r["penalty_kill_pct"],
                "clinch": r["clinch"],
                "in_playoff_position": in_spot,
            }
        )
    # A single league-wide table (pre-2026-27) shouldn't be labelled with a conference.
    if len(groups) == 1:
        next(iter(groups.values()))["name"] = "PWHL"
    updated = max((r["updated_at"] for r in rows), default=None)
    return {
        "season_id": season_id,
        "playoff_spots_per_group": playoff_spots_per_group,
        "updated_at": updated,
        "groups": [g | {"playoff_line_after_rank": playoff_spots_per_group}
                   for _, g in sorted(groups.items())],
    }  # fmt: skip


# -- stats ------------------------------------------------------------------------------

FORWARD_POSITIONS = ("C", "LW", "RW", "F")
DEFENCE_POSITIONS = ("D", "LD", "RD")

SKATER_SORTS = {
    "points", "goals", "assists", "games_played", "plus_minus", "penalty_minutes", "shots",
    "shooting_pct", "power_play_goals", "power_play_assists", "short_handed_goals",
    "game_winning_goals", "hits", "blocked_shots", "faceoff_pct", "points_per_game", "name",
    "toi_per_game_seconds",
}  # fmt: skip
GOALIE_SORTS = {
    "save_pct", "gaa", "wins", "losses", "games_played", "shutouts", "saves", "shots_against",
    "goals_against", "minutes", "name",
}  # fmt: skip


def _position_clause(position: str | None, column: str) -> tuple[str, list]:
    if not position:
        return "", []
    position = position.upper()
    group = FORWARD_POSITIONS if position == "F" else DEFENCE_POSITIONS if position == "D" else None
    if group:
        return f" AND {column} IN ({','.join('?' * len(group))})", list(group)
    return f" AND {column} = ?", [position]


# Stats where lower is better sort ascending unless the caller says otherwise.
ASCENDING_BY_DEFAULT = {"gaa", "goals_against", "losses", "name"}


def _order(sort: str, order: str | None, allowed: set[str], default: str) -> str:
    sort = sort if sort in allowed else default
    if order is None:
        order = "asc" if sort in ASCENDING_BY_DEFAULT else "desc"
    direction = "ASC" if order.lower() == "asc" else "DESC"
    secondary = "name ASC" if sort != "name" else "player_id ASC"
    return f"ORDER BY {sort} IS NULL, {sort} {direction}, {secondary}"


def _split_game_filter(
    season_id: int,
    tz: ZoneInfo,
    *,
    home_away: str | None,
    opponent_id: int | None,
    date_from: date | None,
    date_to: date | None,
    alias: str,
) -> tuple[str, list]:
    where = ["g.season_id = ?", "g.status = 'final'"]
    params: list[Any] = [season_id]
    if home_away == "home":
        where.append(f"{alias}.team_id = g.home_team_id")
    elif home_away == "away":
        where.append(f"{alias}.team_id = g.away_team_id")
    if opponent_id is not None:
        where.append(
            f"(CASE WHEN {alias}.team_id = g.home_team_id THEN g.away_team_id "
            f"ELSE g.home_team_id END) = ?"
        )
        params.append(opponent_id)
    if date_from:
        where.append("g.start_time >= ?")
        params.append(local_day_bounds(date_from, tz)[0])
    if date_to:
        where.append("g.start_time < ?")
        params.append(local_day_bounds(date_to, tz)[1])
    return " AND ".join(where), params


def _page(conn, sql: str, params: list, limit: int, offset: int) -> dict[str, Any]:
    total = conn.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]
    rows = conn.execute(f"{sql} LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "rows": [dict(r) for r in rows]}


def skater_stats(
    conn: sqlite3.Connection,
    season_id: int,
    tz: ZoneInfo,
    *,
    team_id: int | None = None,
    position: str | None = None,
    rookies: bool = False,
    active_only: bool = False,
    min_games: int = 0,
    sort: str = "points",
    order: str | None = None,
    limit: int = 50,
    offset: int = 0,
    home_away: str | None = None,
    opponent_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    last_n: int | None = None,
) -> dict[str, Any]:
    split = any(v is not None for v in (home_away, opponent_id, date_from, date_to, last_n))
    pos_sql, pos_params = _position_clause(position, "base.position")
    filters = pos_sql
    params: list[Any] = list(pos_params)
    if rookies:
        filters += " AND base.rookie = 1"
    if active_only:
        filters += " AND base.active = 1"
    if team_id is not None:
        filters += " AND base.team_id = ?"
        params.append(team_id)
    if min_games:
        filters += " AND base.games_played >= ?"
        params.append(min_games)

    if not split:
        sql = f"""
            SELECT * FROM (
              SELECT player_id, name, team_id, team_code, position, rookie, active,
                games_played, goals, assists, points, plus_minus, penalty_minutes, shots,
                shooting_pct, power_play_goals, power_play_assists, short_handed_goals,
                short_handed_assists, game_winning_goals, hits, blocked_shots, faceoff_wins,
                faceoff_attempts,
                ROUND(100.0 * faceoff_wins / NULLIF(faceoff_attempts, 0), 1) AS faceoff_pct,
                ROUND(1.0 * points / NULLIF(games_played, 0), 2) AS points_per_game,
                toi_per_game,
                CAST(substr(toi_per_game, 1, instr(toi_per_game, ':') - 1) AS INTEGER) * 60
                  + CAST(substr(toi_per_game, instr(toi_per_game, ':') + 1) AS INTEGER)
                  AS toi_per_game_seconds
              FROM skater_season_stats WHERE season_id = ?
            ) base WHERE 1=1 {filters}
            {_order(sort, order, SKATER_SORTS, "points")}"""
        result = _page(conn, sql, [season_id, *params], limit, offset)
        result["split"] = None
        return result

    game_where, game_params = _split_game_filter(
        season_id, tz, home_away=home_away, opponent_id=opponent_id,
        date_from=date_from, date_to=date_to, alias="s",
    )  # fmt: skip
    ranked = f"""
        SELECT s.*, g.start_time,
          ROW_NUMBER() OVER (PARTITION BY s.player_id ORDER BY g.start_time DESC) AS recency
        FROM skater_game_stats s JOIN games g ON g.id = s.game_id
        WHERE {game_where}"""
    last_n_sql = " AND recency <= ?" if last_n else ""
    sql = f"""
        SELECT * FROM (
          SELECT agg.player_id,
            COALESCE(ss.name, p.first_name || ' ' || p.last_name) AS name,
            COALESCE(ss.team_id, agg.last_team_id) AS team_id, ss.team_code,
            COALESCE(ss.position, p.position) AS position,
            COALESCE(ss.rookie, 0) AS rookie, COALESCE(ss.active, 1) AS active,
            agg.games_played, agg.goals, agg.assists, agg.points, agg.plus_minus,
            agg.penalty_minutes, agg.shots,
            ROUND(100.0 * agg.goals / NULLIF(agg.shots, 0), 1) AS shooting_pct,
            NULL AS power_play_goals, NULL AS power_play_assists, NULL AS short_handed_goals,
            NULL AS short_handed_assists, NULL AS game_winning_goals,
            agg.hits, agg.blocked_shots, agg.faceoff_wins, agg.faceoff_attempts,
            ROUND(100.0 * agg.faceoff_wins / NULLIF(agg.faceoff_attempts, 0), 1) AS faceoff_pct,
            ROUND(1.0 * agg.points / NULLIF(agg.games_played, 0), 2) AS points_per_game,
            agg.toi_per_game_seconds,
            printf('%d:%02d', agg.toi_per_game_seconds / 60, agg.toi_per_game_seconds % 60)
              AS toi_per_game
          FROM (
            SELECT player_id, COUNT(*) AS games_played, SUM(goals) AS goals,
              SUM(assists) AS assists, SUM(points) AS points, SUM(plus_minus) AS plus_minus,
              SUM(penalty_minutes) AS penalty_minutes, SUM(shots) AS shots, SUM(hits) AS hits,
              SUM(blocked_shots) AS blocked_shots, SUM(faceoff_wins) AS faceoff_wins,
              SUM(faceoff_attempts) AS faceoff_attempts,
              CAST(AVG(toi_seconds) AS INTEGER) AS toi_per_game_seconds,
              MAX(team_id) AS last_team_id
            FROM ({ranked}) WHERE 1=1 {last_n_sql}
            GROUP BY player_id
          ) agg
          LEFT JOIN skater_season_stats ss
            ON ss.player_id = agg.player_id AND ss.season_id = ?
          LEFT JOIN players p ON p.id = agg.player_id
        ) base WHERE 1=1 {filters}
        {_order(sort, order, SKATER_SORTS, "points")}"""
    all_params = [*game_params, *([last_n] if last_n else []), season_id, *params]
    result = _page(conn, sql, all_params, limit, offset)
    result["split"] = {
        "home_away": home_away, "opponent_id": opponent_id, "last_n": last_n,
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "note": "Splits are computed from box scores; PP/SH/GWG columns aren't available.",
    }  # fmt: skip
    return result


def goalie_stats(
    conn: sqlite3.Connection,
    season_id: int,
    tz: ZoneInfo,
    *,
    team_id: int | None = None,
    rookies: bool = False,
    active_only: bool = False,
    min_games: int = 0,
    sort: str = "save_pct",
    order: str | None = None,
    limit: int = 50,
    offset: int = 0,
    home_away: str | None = None,
    opponent_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    last_n: int | None = None,
) -> dict[str, Any]:
    split = any(v is not None for v in (home_away, opponent_id, date_from, date_to, last_n))
    filters, params = "", []
    if rookies:
        filters += " AND base.rookie = 1"
    if active_only:
        filters += " AND base.active = 1"
    if team_id is not None:
        filters += " AND base.team_id = ?"
        params.append(team_id)
    if min_games:
        filters += " AND base.games_played >= ?"
        params.append(min_games)
    if not split:
        sql = f"""
            SELECT * FROM (
              SELECT player_id, name, team_id, team_code, rookie, active, games_played,
                minutes, wins, losses, ot_losses, shootout_losses, shots_against, saves,
                goals_against, save_pct, gaa, shutouts
              FROM goalie_season_stats WHERE season_id = ?
            ) base WHERE 1=1 {filters}
            {_order(sort, order, GOALIE_SORTS, "save_pct")}"""
        result = _page(conn, sql, [season_id, *params], limit, offset)
        result["split"] = None
        return result

    game_where, game_params = _split_game_filter(
        season_id, tz, home_away=home_away, opponent_id=opponent_id,
        date_from=date_from, date_to=date_to, alias="s",
    )  # fmt: skip
    ranked = f"""
        SELECT s.*, g.start_time,
          (SELECT COUNT(*) FROM goalie_game_stats o
            WHERE o.game_id = s.game_id AND o.team_id = s.team_id AND o.toi_seconds > 0)
            AS team_goalies,
          ROW_NUMBER() OVER (PARTITION BY s.player_id ORDER BY g.start_time DESC) AS recency
        FROM goalie_game_stats s JOIN games g ON g.id = s.game_id
        WHERE {game_where} AND s.toi_seconds > 0"""
    last_n_sql = " AND recency <= ?" if last_n else ""
    sql = f"""
        SELECT * FROM (
          SELECT agg.player_id,
            COALESCE(gs.name, p.first_name || ' ' || p.last_name) AS name,
            COALESCE(gs.team_id, agg.last_team_id) AS team_id, gs.team_code,
            COALESCE(gs.rookie, 0) AS rookie, COALESCE(gs.active, 1) AS active,
            agg.games_played, agg.toi_seconds / 60 AS minutes, agg.wins, agg.losses,
            agg.ot_losses, agg.shootout_losses, agg.shots_against, agg.saves,
            agg.goals_against,
            ROUND(1.0 * agg.saves / NULLIF(agg.shots_against, 0), 3) AS save_pct,
            ROUND(3600.0 * agg.goals_against / NULLIF(agg.toi_seconds, 0), 2) AS gaa,
            agg.shutouts
          FROM (
            SELECT player_id, COUNT(*) AS games_played, SUM(toi_seconds) AS toi_seconds,
              SUM(decision = 'W') AS wins, SUM(decision = 'L') AS losses,
              SUM(decision = 'OTL') AS ot_losses, SUM(decision = 'SOL') AS shootout_losses,
              SUM(shots_against) AS shots_against, SUM(saves) AS saves,
              SUM(goals_against) AS goals_against,
              SUM(decision = 'W' AND goals_against = 0 AND team_goalies = 1) AS shutouts,
              MAX(team_id) AS last_team_id
            FROM ({ranked}) WHERE 1=1 {last_n_sql}
            GROUP BY player_id
          ) agg
          LEFT JOIN goalie_season_stats gs
            ON gs.player_id = agg.player_id AND gs.season_id = ?
          LEFT JOIN players p ON p.id = agg.player_id
        ) base WHERE 1=1 {filters}
        {_order(sort, order, GOALIE_SORTS, "save_pct")}"""
    all_params = [*game_params, *([last_n] if last_n else []), season_id, *params]
    result = _page(conn, sql, all_params, limit, offset)
    result["split"] = {
        "home_away": home_away, "opponent_id": opponent_id, "last_n": last_n,
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "note": "Splits are computed from box scores.",
    }  # fmt: skip
    return result


# -- players ----------------------------------------------------------------------------


def cached_profile(
    conn: sqlite3.Connection, player_id: int, season_id: int
) -> tuple[dict, datetime] | None:
    row = conn.execute(
        "SELECT payload, fetched_at FROM player_profiles WHERE player_id = ? AND season_id = ?",
        (player_id, season_id),
    ).fetchone()
    if not row:
        return None
    return loads(row["payload"]), datetime.fromisoformat(row["fetched_at"])


def player_awards(conn: sqlite3.Connection, player_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT award, season_label, result, team_code FROM awards
           WHERE player_id = ? ORDER BY season_label DESC, result DESC, award""",
        (player_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def player_season_line(
    conn: sqlite3.Connection, player_id: int, season_id: int
) -> dict[str, Any] | None:
    for table in ("skater_season_stats", "goalie_season_stats"):
        row = conn.execute(
            f"SELECT * FROM {table} WHERE player_id = ? AND season_id = ?",
            (player_id, season_id),
        ).fetchone()
        if row:
            line = dict(row)
            line["extra"] = loads(line["extra"]) or {}
            line["type"] = "goalie" if table.startswith("goalie") else "skater"
            return line
    return None


def drop_unplayed_games(conn: sqlite3.Connection, profile: dict[str, Any]) -> dict[str, Any]:
    """The feed's game log includes today's not-yet-played game (all zeros) and counts it in
    the totals' games played. Drop games we know haven't finished and fix the count."""
    log = profile.get("game_log") or []
    ids = {g.get("game_id") for g in log if g.get("game_id")}
    if not ids:
        return profile
    marks = ",".join("?" * len(ids))
    unplayed = {
        r["id"]
        for r in conn.execute(
            f"SELECT id FROM games WHERE id IN ({marks}) AND status != 'final'", tuple(ids)
        )
    }
    if not unplayed:
        return profile
    kept = [g for g in log if g.get("game_id") not in unplayed]
    totals = dict(profile.get("game_log_totals") or {})
    if "games_played" in totals:
        totals["games_played"] = len(kept)
    return profile | {"game_log": kept, "game_log_totals": totals or None}


def player_summary(profile: dict[str, Any], season_line: dict | None, awards: list, n: int = 5):
    """MLB-style "Summary": latest season, career totals, last few games, award count."""
    latest = season_line or (profile["career_regular"][0] if profile["career_regular"] else None)
    game_log = sorted(
        profile.get("game_log") or [], key=lambda g: g.get("date_played") or "", reverse=True
    )
    return {
        "bio": profile["bio"],
        "latest_season": latest,
        "career": {
            "regular_season": profile.get("career_regular_total"),
            "playoffs": profile.get("career_playoffs_total"),
        },
        "last_games": game_log[:n],
        "awards_count": sum(1 for a in awards if a["result"] == "winner"),
    }


def player_stats(profile: dict[str, Any]) -> dict[str, Any]:
    """MLB-style "Stats": season-by-season career tables + the selected season's game log."""
    return {
        "bio": profile["bio"],
        "season_id": profile.get("season_id"),
        "career": {
            "regular_season": {
                "seasons": profile.get("career_regular") or [],
                "total": profile.get("career_regular_total"),
            },
            "playoffs": {
                "seasons": profile.get("career_playoffs") or [],
                "total": profile.get("career_playoffs_total"),
            },
        },
        "game_log": profile.get("game_log") or [],
        "game_log_totals": profile.get("game_log_totals"),
        "available_seasons": profile.get("seasons") or [],
    }


def utc_now() -> datetime:
    return datetime.now(UTC)
