"""Write path: persist normalized feed models into SQLite.

Every function is idempotent (upserts), so re-running a sync is always safe.
"""

import sqlite3
from collections.abc import Iterable
from datetime import date

from .db import dumps, iso, transaction, utcnow
from .feed.models import (
    AwardEntry,
    BoxScore,
    Game,
    GoalieSeasonLine,
    LiveGameState,
    PlayerProfile,
    PlayerRef,
    PlayEvent,
    Season,
    SkaterSeasonLine,
    StandingRow,
    Team,
)


def _now() -> str:
    return iso(utcnow())


def _date(value: date | None) -> str | None:
    return value.isoformat() if value else None


# -- reference data -------------------------------------------------------------------


def save_seasons(conn: sqlite3.Connection, seasons: Iterable[Season], current_id: int | None):
    with transaction(conn):
        for s in seasons:
            conn.execute(
                """INSERT INTO seasons
                     (id, name, short_name, kind, start_date, end_date, is_current)
                   VALUES (?, ?, ?, ?, ?, ?, 0)
                   ON CONFLICT (id) DO UPDATE SET name=excluded.name,
                     short_name=excluded.short_name, kind=excluded.kind,
                     start_date=excluded.start_date, end_date=excluded.end_date""",
                (s.id, s.name, s.short_name, s.kind, _date(s.start_date), _date(s.end_date)),
            )
        if current_id is not None:
            conn.execute("UPDATE seasons SET is_current = (id = ?)", (current_id,))


def mark_season_loaded(conn: sqlite3.Connection, season_id: int) -> None:
    conn.execute("UPDATE seasons SET loaded_at = ? WHERE id = ?", (_now(), season_id))


def save_teams(conn: sqlite3.Connection, season_id: int, teams: Iterable[Team]) -> None:
    with transaction(conn):
        for t in teams:
            conn.execute(
                """INSERT INTO teams (id, code, name, city, nickname, logo_url)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT (id) DO UPDATE SET code=excluded.code, name=excluded.name,
                     city=excluded.city, nickname=excluded.nickname, logo_url=excluded.logo_url""",
                (t.id, t.code, t.name, t.city, t.nickname, t.logo_url),
            )
            conn.execute(
                """INSERT INTO team_seasons (team_id, season_id, conference_id, conference_name)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT (team_id, season_id) DO UPDATE SET
                     conference_id=excluded.conference_id,
                     conference_name=excluded.conference_name""",
                (t.id, season_id, t.division_id, t.division_name),
            )


def save_players(conn: sqlite3.Connection, players: Iterable[PlayerRef]) -> None:
    now = _now()
    for p in players:
        conn.execute(
            """INSERT INTO players (id, first_name, last_name, position, jersey, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT (id) DO UPDATE SET
                 first_name=COALESCE(excluded.first_name, players.first_name),
                 last_name=COALESCE(excluded.last_name, players.last_name),
                 position=COALESCE(excluded.position, players.position),
                 jersey=COALESCE(excluded.jersey, players.jersey),
                 updated_at=excluded.updated_at""",
            (p.id, p.first_name, p.last_name, p.position, p.jersey, now),
        )


def _team_ids_by_code(conn: sqlite3.Connection) -> dict[str, int]:
    return {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM teams")}


# -- games ------------------------------------------------------------------------------


def save_schedule(conn: sqlite3.Connection, games: Iterable[Game]) -> int:
    """Upsert schedule rows. Live state columns owned by the scorebar are only overwritten
    when the schedule says the game is final (the schedule lags during live games)."""
    now, count = _now(), 0
    with transaction(conn):
        for g in games:
            count += 1
            conn.execute(
                """INSERT INTO games (id, season_id, game_number, start_time, time_tbd,
                     home_team_id, away_team_id, status, status_code, status_text, home_score,
                     away_score, period, overtime, shootout, venue, attendance, broadcasters,
                     feed_modified_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (id) DO UPDATE SET
                     season_id=excluded.season_id, game_number=excluded.game_number,
                     start_time=excluded.start_time, time_tbd=excluded.time_tbd,
                     home_team_id=excluded.home_team_id, away_team_id=excluded.away_team_id,
                     venue=excluded.venue, broadcasters=excluded.broadcasters,
                     attendance=COALESCE(excluded.attendance, games.attendance),
                     overtime=excluded.overtime, shootout=excluded.shootout,
                     feed_modified_at=excluded.feed_modified_at,
                     status=CASE WHEN excluded.status = 'final' OR games.status = 'scheduled'
                                 THEN excluded.status ELSE games.status END,
                     status_code=CASE WHEN excluded.status = 'final' OR games.status = 'scheduled'
                                 THEN excluded.status_code ELSE games.status_code END,
                     status_text=CASE WHEN excluded.status = 'final' OR games.status = 'scheduled'
                                 THEN excluded.status_text ELSE games.status_text END,
                     home_score=CASE WHEN excluded.status = 'final'
                                 THEN excluded.home_score ELSE games.home_score END,
                     away_score=CASE WHEN excluded.status = 'final'
                                 THEN excluded.away_score ELSE games.away_score END,
                     period=CASE WHEN excluded.status = 'final'
                                 THEN excluded.period ELSE games.period END,
                     updated_at=excluded.updated_at""",
                (
                    g.id, g.season_id, g.game_number, iso(g.start_time), int(g.time_tbd),
                    g.home_team_id, g.away_team_id, g.status.value, g.status_code,
                    g.status_text, g.home_score, g.away_score, g.period, int(g.overtime),
                    int(g.shootout), g.venue, g.attendance, dumps(g.broadcasters),
                    iso(g.last_modified), now,
                ),
            )  # fmt: skip
    return count


def save_live_state(
    conn: sqlite3.Connection, state: LiveGameState
) -> tuple[str, int | None] | None:
    """Apply a scorebar row. Returns the previous (status, status_code), or None if the game
    isn't in the schedule yet."""
    row = conn.execute("SELECT status, status_code FROM games WHERE id = ?", (state.id,)).fetchone()
    if row is None:
        return None
    conn.execute(
        """UPDATE games SET status=?, status_code=?, status_text=?, home_score=?, away_score=?,
             period=?, period_label=?, clock_seconds=?, intermission=?, updated_at=?
           WHERE id=?""",
        (
            state.status.value, state.status_code, state.status_text, state.home_score,
            state.away_score, state.period, state.period_label, state.clock_seconds,
            int(state.intermission), _now(), state.id,
        ),
    )  # fmt: skip
    return row["status"], row["status_code"]


def save_box_score(conn: sqlite3.Connection, box: BoxScore) -> None:
    now = _now()
    with transaction(conn):
        conn.execute(
            """INSERT INTO game_boxscores (game_id, payload, fetched_at) VALUES (?, ?, ?)
               ON CONFLICT (game_id) DO UPDATE SET payload=excluded.payload,
                 fetched_at=excluded.fetched_at""",
            (box.game_id, box.model_dump_json(), now),
        )
        conn.execute("DELETE FROM skater_game_stats WHERE game_id = ?", (box.game_id,))
        conn.execute("DELETE FROM goalie_game_stats WHERE game_id = ?", (box.game_id,))
        refs: list[PlayerRef] = []
        for team in (box.home, box.away):
            for s in team.skaters:
                refs.append(s.player)
                conn.execute(
                    """INSERT INTO skater_game_stats (game_id, player_id, team_id, jersey,
                         position, starting, goals, assists, points, penalty_minutes,
                         plus_minus, shots, hits, blocked_shots, faceoff_wins, faceoff_attempts,
                         toi_seconds)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        box.game_id, s.player.id, team.team_id, s.player.jersey,
                        s.player.position, int(s.starting), s.goals, s.assists, s.points,
                        s.penalty_minutes, s.plus_minus, s.shots, s.hits, s.blocked_shots,
                        s.faceoff_wins, s.faceoff_attempts, s.toi_seconds,
                    ),
                )  # fmt: skip
            for g in team.goalies:
                refs.append(g.player)
                conn.execute(
                    """INSERT INTO goalie_game_stats (game_id, player_id, team_id, jersey,
                         starting, shots_against, goals_against, saves, toi_seconds, decision)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        box.game_id, g.player.id, team.team_id, g.player.jersey,
                        int(g.starting), g.shots_against, g.goals_against, g.saves,
                        g.toi_seconds, g.decision,
                    ),
                )  # fmt: skip
        refs += [g.scorer for g in box.goals] + [a for g in box.goals for a in g.assists]
        refs += [p.player for p in box.penalties if p.player]
        save_players(conn, refs)
        if box.attendance:
            conn.execute("UPDATE games SET attendance=? WHERE id=?", (box.attendance, box.game_id))


def save_events(conn: sqlite3.Connection, game_id: int, events: list[PlayEvent]) -> dict:
    """Replace a game's events, returning which keys were added/changed/removed."""
    existing = {
        r["key"]: r
        for r in conn.execute(
            "SELECT key, seq, details, x, y, period_seconds FROM game_events WHERE game_id=?",
            (game_id,),
        )
    }
    incoming = {e.key: e for e in events}
    added = [k for k in incoming if k not in existing]
    removed = [k for k in existing if k not in incoming]
    changed = [
        k
        for k, e in incoming.items()
        if k in existing
        and (
            existing[k]["details"] != dumps(e.details)
            or existing[k]["x"] != e.x
            or existing[k]["y"] != e.y
            or existing[k]["period_seconds"] != e.period_seconds
        )
    ]
    with transaction(conn):
        if removed:
            conn.executemany(
                "DELETE FROM game_events WHERE game_id=? AND key=?",
                [(game_id, k) for k in removed],
            )
        conn.executemany(
            """INSERT INTO game_events (game_id, key, seq, type, period, period_label,
                 period_seconds, team_id, player_id, secondary_player_id, goalie_id, x, y, details)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (game_id, key) DO UPDATE SET seq=excluded.seq, type=excluded.type,
                 period=excluded.period, period_label=excluded.period_label,
                 period_seconds=excluded.period_seconds, team_id=excluded.team_id,
                 player_id=excluded.player_id, secondary_player_id=excluded.secondary_player_id,
                 goalie_id=excluded.goalie_id, x=excluded.x, y=excluded.y,
                 details=excluded.details""",
            [
                (
                    game_id, e.key, e.seq, e.type, e.period, e.period_label, e.period_seconds,
                    e.team_id, e.player_id, e.secondary_player_id, e.goalie_id, e.x, e.y,
                    dumps(e.details),
                )
                for e in events
            ],
        )  # fmt: skip
    return {"added": added, "changed": changed, "removed": removed}


def mark_detail_synced(conn: sqlite3.Connection, game_id: int, *, final: bool) -> None:
    now = _now()
    if final:
        conn.execute(
            """UPDATE games SET detail_synced_at=?,
                 final_rechecks = CASE WHEN finalized_at IS NULL THEN 0 ELSE final_rechecks + 1 END,
                 finalized_at = COALESCE(finalized_at, ?)
               WHERE id=?""",
            (now, now, game_id),
        )
    else:
        conn.execute("UPDATE games SET detail_synced_at=? WHERE id=?", (now, game_id))


def save_preview(conn: sqlite3.Connection, game_id: int, payload: dict) -> None:
    conn.execute(
        """INSERT INTO game_previews (game_id, payload, fetched_at) VALUES (?, ?, ?)
           ON CONFLICT (game_id) DO UPDATE SET payload=excluded.payload,
             fetched_at=excluded.fetched_at""",
        (game_id, dumps(payload), _now()),
    )


# -- standings & stats ------------------------------------------------------------------


def save_standings(conn: sqlite3.Connection, season_id: int, rows: Iterable[StandingRow]) -> None:
    by_code = _team_ids_by_code(conn)
    now = _now()
    with transaction(conn):
        conn.execute("DELETE FROM standings WHERE season_id=?", (season_id,))
        for r in rows:
            team_id = r.team_id or by_code.get(r.team_code)
            if team_id is None:
                continue
            conn.execute(
                """INSERT INTO standings (season_id, team_id, group_index, rank, overall_rank,
                     games_played, regulation_wins, non_regulation_wins, regulation_losses,
                     non_regulation_losses, points, goals_for, goals_against, points_pct, streak,
                     games_remaining, clinch, ot_wins, ot_losses, shootout_wins, shootout_losses,
                     power_play_goals, power_play_opportunities, power_play_pct,
                     power_play_goals_against, times_short_handed, penalty_kill_pct,
                     short_handed_goals_for, short_handed_goals_against, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                           ?, ?, ?, ?, ?, ?)""",
                (
                    season_id, team_id, r.group_index, r.rank, r.overall_rank, r.games_played,
                    r.regulation_wins, r.non_regulation_wins, r.regulation_losses,
                    r.non_regulation_losses, r.points, r.goals_for, r.goals_against,
                    r.points_pct, r.streak, r.games_remaining, r.clinch, r.ot_wins, r.ot_losses,
                    r.shootout_wins, r.shootout_losses, r.power_play_goals,
                    r.power_play_opportunities, r.power_play_pct, r.power_play_goals_against,
                    r.times_short_handed, r.penalty_kill_pct, r.short_handed_goals_for,
                    r.short_handed_goals_against, now,
                ),
            )  # fmt: skip


def save_skater_stats(
    conn: sqlite3.Connection, season_id: int, rows: Iterable[SkaterSeasonLine]
) -> None:
    by_code = _team_ids_by_code(conn)
    now = _now()
    with transaction(conn):
        conn.execute("DELETE FROM skater_season_stats WHERE season_id=?", (season_id,))
        for r in rows:
            conn.execute(
                """INSERT INTO skater_season_stats (season_id, player_id, name, team_id,
                     team_code, position, rookie, active, games_played, goals, assists, points,
                     plus_minus, penalty_minutes, shots, shooting_pct, power_play_goals,
                     power_play_assists, short_handed_goals, short_handed_assists,
                     game_winning_goals, hits, blocked_shots, faceoff_wins, faceoff_attempts,
                     toi_per_game, extra, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                           ?, ?, ?, ?)""",
                (
                    season_id, r.player_id, r.name, by_code.get(r.team_code or ""), r.team_code,
                    r.position, int(r.rookie), int(r.active), r.games_played, r.goals,
                    r.assists, r.points, r.plus_minus, r.penalty_minutes, r.shots,
                    r.shooting_pct, r.power_play_goals, r.power_play_assists,
                    r.short_handed_goals, r.short_handed_assists, r.game_winning_goals, r.hits,
                    r.blocked_shots, r.faceoff_wins, r.faceoff_attempts, r.toi_per_game,
                    dumps(r.extra), now,
                ),
            )  # fmt: skip


def save_goalie_stats(
    conn: sqlite3.Connection, season_id: int, rows: Iterable[GoalieSeasonLine]
) -> None:
    by_code = _team_ids_by_code(conn)
    now = _now()
    with transaction(conn):
        conn.execute("DELETE FROM goalie_season_stats WHERE season_id=?", (season_id,))
        for r in rows:
            conn.execute(
                """INSERT INTO goalie_season_stats (season_id, player_id, name, team_id,
                     team_code, rookie, active, games_played, minutes, wins, losses, ot_losses,
                     shootout_losses, shots_against, saves, goals_against, save_pct, gaa,
                     shutouts, extra, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    season_id, r.player_id, r.name, by_code.get(r.team_code or ""), r.team_code,
                    int(r.rookie), int(r.active), r.games_played, r.minutes, r.wins, r.losses,
                    r.ot_losses, r.shootout_losses, r.shots_against, r.saves, r.goals_against,
                    r.save_pct, r.gaa, r.shutouts, dumps(r.extra), now,
                ),
            )  # fmt: skip


# -- players & awards -------------------------------------------------------------------


def save_player_profile(conn: sqlite3.Connection, profile: PlayerProfile, season_id: int) -> None:
    bio = profile.bio
    with transaction(conn):
        conn.execute(
            """INSERT INTO player_profiles (player_id, season_id, payload, fetched_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT (player_id, season_id) DO UPDATE SET payload=excluded.payload,
                 fetched_at=excluded.fetched_at""",
            (bio.id, season_id, profile.model_dump_json(), _now()),
        )
        save_players(
            conn,
            [PlayerRef(id=bio.id, first_name=bio.first_name, last_name=bio.last_name,
                       jersey=bio.jersey, position=bio.position)],
        )  # fmt: skip


def save_awards(conn: sqlite3.Connection, entries: Iterable[AwardEntry]) -> None:
    now = _now()
    with transaction(conn):
        conn.execute("DELETE FROM awards")
        conn.executemany(
            """INSERT OR REPLACE INTO awards (award, season_label, result, name, team_code,
                 player_id, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (e.award, e.season_label, e.result, e.name, e.team_code, e.player_id, now)
                for e in entries
            ],
        )


# -- sync bookkeeping -------------------------------------------------------------------


def record_job(conn: sqlite3.Connection, job: str, error: str | None = None) -> None:
    now = _now()
    if error is None:
        conn.execute(
            """INSERT INTO sync_state (job, last_success_at) VALUES (?, ?)
               ON CONFLICT (job) DO UPDATE SET last_success_at=excluded.last_success_at""",
            (job, now),
        )
    else:
        conn.execute(
            """INSERT INTO sync_state (job, last_error_at, last_error) VALUES (?, ?, ?)
               ON CONFLICT (job) DO UPDATE SET last_error_at=excluded.last_error_at,
                 last_error=excluded.last_error""",
            (job, now, error[:2000]),
        )
