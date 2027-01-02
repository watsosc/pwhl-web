"""Turn raw HockeyTech payloads into the models in ``models.py``.

Every function takes already-decoded JSON (see ``parse.unwrap_jsonp``) and is pure,
so they can be unit-tested against recorded fixtures.
"""

import re
from collections import Counter
from typing import Any

from .models import (
    BoxScore,
    Game,
    GameStatus,
    GoalieGameLine,
    GoalieSeasonLine,
    GoalSummary,
    LiveGameState,
    PenaltySummary,
    PeriodScore,
    PlayerBio,
    PlayerProfile,
    PlayerRef,
    PlayEvent,
    Season,
    SkaterGameLine,
    SkaterSeasonLine,
    StandingRow,
    Team,
    TeamBox,
)
from .parse import (
    clock_to_seconds,
    iter_section_rows,
    split_clinch_marker,
    to_bool,
    to_date,
    to_datetime,
    to_float,
    to_int,
    to_str,
)

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

# Observed on live games (Dec 31 2026):
#   1 = scheduled, 2 = in progress ("14:32 2nd"), 3 = "Unofficial Final" (game over, stats
#   not yet signed off; lasts ~10-30 min), 4 = "Final" (official).
_STATUS_BY_CODE = {
    1: GameStatus.SCHEDULED,
    2: GameStatus.LIVE,
    3: GameStatus.FINAL,
    4: GameStatus.FINAL,
}
UNOFFICIAL_FINAL_CODE = 3
OFFICIAL_FINAL_CODE = 4


def game_status(code: Any) -> GameStatus:
    return _STATUS_BY_CODE.get(to_int(code), GameStatus.UNKNOWN)


def period_number(period: Any) -> int | None:
    """Map feed period ids ("1", "4", "OT1", "OT2", "SO") to 1-based period numbers.

    Overtime periods continue after the 3rd (OT1 -> 4). Shootouts return None.
    """
    if isinstance(period, dict):
        period = period.get("id")
    text = to_str(period)
    if text is None:
        return None
    number = to_int(text)
    if number is not None:
        return number
    upper = text.upper()
    if upper.startswith("OT"):
        return 3 + (to_int(upper[2:]) or 1)
    return None


def period_label(period: Any) -> str | None:
    if not isinstance(period, dict):
        number = period_number(period)
        return _default_period_label(number) if number else to_str(period)
    number = period_number(period)
    return to_str(period.get("longName")) or _default_period_label(number)


def _default_period_label(number: int | None) -> str | None:
    if number is None:
        return None
    if number <= 3:
        return {1: "1st", 2: "2nd", 3: "3rd"}[number]
    ot = number - 3
    return "OT" if ot == 1 else f"{ot}OT"


def player_ref(raw: Any) -> PlayerRef | None:
    if not isinstance(raw, dict):
        return None
    info = raw.get("info") if isinstance(raw.get("info"), dict) else raw
    pid = to_int(info.get("id") if "id" in info else info.get("playerId"))
    if not pid:
        return None
    jersey = to_int(info.get("jerseyNumber"))
    return PlayerRef(
        id=pid,
        first_name=to_str(info.get("firstName")),
        last_name=to_str(info.get("lastName")),
        jersey=jersey or None,
        position=to_str(info.get("position")),
    )


def _pid(raw: Any) -> int | None:
    ref = player_ref(raw)
    return ref.id if ref else None


def _team_id(raw: Any) -> int | None:
    if isinstance(raw, dict):
        return to_int(raw.get("id"))
    return to_int(raw)


# ---------------------------------------------------------------------------
# Reference data (modulekit)
# ---------------------------------------------------------------------------


def seasons(payload: dict[str, Any]) -> list[Season]:
    rows = payload.get("SiteKit", {}).get("Seasons") or []
    out = []
    for row in rows:
        name = row.get("season_name") or ""
        if to_bool(row.get("playoff")):
            kind = "playoff"
        elif "pre" in name.lower():
            kind = "preseason"
        else:
            kind = "regular"
        out.append(
            Season(
                id=to_int(row["season_id"]),
                name=name,
                short_name=to_str(row.get("shortname")),
                kind=kind,
                start_date=to_date(row.get("start_date")),
                end_date=to_date(row.get("end_date")),
            )
        )
    return out


def teams(payload: dict[str, Any]) -> list[Team]:
    rows = payload.get("SiteKit", {}).get("Teamsbyseason") or []
    return [
        Team(
            id=to_int(row["id"]),
            code=row.get("code") or "",
            name=row.get("name") or "",
            city=to_str(row.get("city")),
            nickname=to_str(row.get("nickname")),
            logo_url=to_str(row.get("team_logo_url")),
            division_id=to_int(row.get("division_id")),
            division_name=to_str(row.get("division_long_name")),
        )
        for row in rows
    ]


def schedule(payload: dict[str, Any]) -> list[Game]:
    rows = payload.get("SiteKit", {}).get("Schedule") or []
    out = []
    for row in rows:
        status = game_status(row.get("status"))
        started = status in (GameStatus.LIVE, GameStatus.FINAL)
        broadcasters = [
            b.get("name")
            for group in (row.get("broadcasters") or {}).values()
            for b in (group or [])
            if isinstance(b, dict) and b.get("name")
        ]
        out.append(
            Game(
                id=to_int(row.get("game_id") or row.get("id")),
                season_id=to_int(row.get("season_id")),
                game_number=to_int(row.get("game_number")),
                start_time=to_datetime(row.get("GameDateISO8601")),
                time_tbd=to_bool(row.get("time_tbd")),
                home_team_id=to_int(row.get("home_team")),
                away_team_id=to_int(row.get("visiting_team")),
                home_score=to_int(row.get("home_goal_count")) if started else None,
                away_score=to_int(row.get("visiting_goal_count")) if started else None,
                status=status,
                status_code=to_int(row.get("status")),
                status_text=to_str(row.get("game_status")),
                period=to_int(row.get("period")) if started else None,
                overtime=to_bool(row.get("overtime")),
                shootout=to_bool(row.get("shootout")),
                venue=to_str(row.get("venue_name")),
                attendance=to_int(row.get("attendance")) or None,
                broadcasters=list(dict.fromkeys(broadcasters)),
                last_modified=to_datetime(row.get("last_modified")),
            )
        )
    return out


def scorebar(payload: dict[str, Any]) -> list[LiveGameState]:
    rows = payload.get("SiteKit", {}).get("Scorebar") or []
    out = []
    for row in rows:
        status = game_status(row.get("GameStatus"))
        # The feed reports period 1 / 00:00 for games that haven't started; drop that noise.
        started = status is not GameStatus.SCHEDULED
        clock = clock_to_seconds(row.get("GameClock")) if started else None
        # The feed never sets its Intermission flag; between periods a live game just sits
        # at 00:00 on the clock.
        intermission = to_bool(row.get("Intermission")) or (
            status is GameStatus.LIVE and clock == 0
        )
        out.append(
            LiveGameState(
                id=to_int(row["ID"]),
                season_id=to_int(row.get("SeasonID")),
                start_time=to_datetime(row.get("GameDateISO8601")),
                home_team_id=to_int(row.get("HomeID")),
                away_team_id=to_int(row.get("VisitorID")),
                home_score=to_int(row.get("HomeGoals")) or 0,
                away_score=to_int(row.get("VisitorGoals")) or 0,
                status=status,
                status_code=to_int(row.get("GameStatus")),
                status_text=to_str(row.get("GameStatusStringLong") or row.get("GameStatusString")),
                period=period_number(row.get("Period")) if started else None,
                period_label=to_str(row.get("PeriodNameLong")) if started else None,
                clock_seconds=clock,
                intermission=intermission,
            )
        )
    return out


# ---------------------------------------------------------------------------
# Game detail (statviewfeed)
# ---------------------------------------------------------------------------


def _team_box(raw: dict[str, Any]) -> TeamBox:
    stats = raw.get("stats") or {}
    skaters = []
    for line in raw.get("skaters") or []:
        ref = player_ref(line)
        if not ref:
            continue
        s = line.get("stats") or {}
        skaters.append(
            SkaterGameLine(
                player=ref,
                starting=to_bool(line.get("starting")),
                goals=to_int(s.get("goals")) or 0,
                assists=to_int(s.get("assists")) or 0,
                points=to_int(s.get("points")) or 0,
                penalty_minutes=to_int(s.get("penaltyMinutes")) or 0,
                plus_minus=to_int(s.get("plusMinus")) or 0,
                shots=to_int(s.get("shots")) or 0,
                hits=to_int(s.get("hits")) or 0,
                blocked_shots=to_int(s.get("blockedShots")) or 0,
                faceoff_wins=to_int(s.get("faceoffWins")) or 0,
                faceoff_attempts=to_int(s.get("faceoffAttempts")) or 0,
                toi_seconds=clock_to_seconds(s.get("toi")),
            )
        )
    # goalieLog has one entry per stint in net; ``result`` is the decision (W/L/OTL/SOL)
    # and is only set for the goalie of record.
    decisions = {
        _pid(entry): to_str(entry.get("result"))
        for entry in raw.get("goalieLog") or []
        if to_str(entry.get("result"))
    }
    goalies = []
    for line in raw.get("goalies") or []:
        ref = player_ref(line)
        if not ref:
            continue
        s = line.get("stats") or {}
        goalies.append(
            GoalieGameLine(
                player=ref,
                starting=to_bool(line.get("starting")),
                shots_against=to_int(s.get("shotsAgainst")) or 0,
                goals_against=to_int(s.get("goalsAgainst")) or 0,
                saves=to_int(s.get("saves")) or 0,
                toi_seconds=clock_to_seconds(s.get("timeOnIce")),
                decision=decisions.get(ref.id),
            )
        )
    return TeamBox(
        team_id=to_int((raw.get("info") or {}).get("id")),
        goals=to_int(stats.get("goals")) or 0,
        shots=to_int(stats.get("shots")) or 0,
        hits=to_int(stats.get("hits")) or 0,
        power_play_goals=to_int(stats.get("powerPlayGoals")) or 0,
        power_play_opportunities=to_int(stats.get("powerPlayOpportunities")) or 0,
        penalty_minutes=to_int(stats.get("penaltyMinuteCount")),
        faceoff_wins=to_int(stats.get("faceoffWins")) or 0,
        faceoff_attempts=to_int(stats.get("faceoffAttempts")) or 0,
        skaters=skaters,
        goalies=goalies,
        coaches=list(raw.get("coaches") or []),
    )


def _goal_summary(raw: dict[str, Any]) -> GoalSummary | None:
    scorer = player_ref(raw.get("scoredBy"))
    team_id = _team_id(raw.get("team"))
    if not scorer or team_id is None:
        return None
    props = raw.get("properties") or {}
    return GoalSummary(
        id=to_int(raw.get("game_goal_id")),
        period=period_number(raw.get("period")) or 0,
        period_seconds=clock_to_seconds(raw.get("time")),
        team_id=team_id,
        scorer=scorer,
        assists=[a for a in (player_ref(x) for x in raw.get("assists") or []) if a],
        power_play=to_bool(props.get("isPowerPlay")),
        short_handed=to_bool(props.get("isShortHanded")),
        empty_net=to_bool(props.get("isEmptyNet")),
        penalty_shot=to_bool(props.get("isPenaltyShot")),
        game_winning=to_bool(props.get("isGameWinningGoal")),
    )


def _penalty_summary(raw: dict[str, Any]) -> PenaltySummary | None:
    team_id = _team_id(raw.get("againstTeam"))
    if team_id is None:
        return None
    return PenaltySummary(
        id=to_int(raw.get("game_penalty_id")),
        period=period_number(raw.get("period")) or 0,
        period_seconds=clock_to_seconds(raw.get("time")),
        team_id=team_id,
        player=player_ref(raw.get("takenBy")),
        served_by=player_ref(raw.get("servedBy")),
        minutes=to_float(raw.get("minutes")) or 0.0,
        description=to_str(raw.get("description")),
    )


def box_score(payload: dict[str, Any]) -> BoxScore:
    details = payload.get("details") or {}
    periods, goals, penalties = [], [], []
    for period in payload.get("periods") or []:
        info = period.get("info") or {}
        number = period_number(info)
        if number is None:
            continue
        stats = period.get("stats") or {}
        periods.append(
            PeriodScore(
                period=number,
                label=period_label(info) or str(number),
                home_goals=to_int(stats.get("homeGoals")) or 0,
                home_shots=to_int(stats.get("homeShots")) or 0,
                away_goals=to_int(stats.get("visitingGoals")) or 0,
                away_shots=to_int(stats.get("visitingShots")) or 0,
            )
        )
        goals.extend(g for g in (_goal_summary(x) for x in period.get("goals") or []) if g)
        penalties.extend(
            p for p in (_penalty_summary(x) for x in period.get("penalties") or []) if p
        )

    officials = [
        {
            "name": " ".join(filter(None, [o.get("firstName"), o.get("lastName")])),
            "role": o.get("role") or "",
        }
        for o in (payload.get("referees") or []) + (payload.get("linesmen") or [])
    ]
    stars = [
        ref
        for ref in (player_ref(m.get("player")) for m in payload.get("mostValuablePlayers") or [])
        if ref
    ]
    return BoxScore(
        game_id=to_int(details.get("id")),
        season_id=to_int(details.get("seasonId")),
        start_time=to_datetime(details.get("GameDateISO8601")),
        venue=to_str(details.get("venue")),
        attendance=to_int(details.get("attendance")) or None,
        started=to_bool(details.get("started")),
        final=to_bool(details.get("final")),
        status_text=to_str(details.get("status")),
        has_shootout=to_bool(payload.get("hasShootout")),
        home=_team_box(payload.get("homeTeam") or {}),
        away=_team_box(payload.get("visitingTeam") or {}),
        periods=periods,
        goals=goals,
        penalties=penalties,
        three_stars=stars,
        officials=officials,
    )


def _event_fields(
    kind: str, d: dict[str, Any], home_team_id: int | None, away_team_id: int | None
) -> dict[str, Any]:
    """Pull the common columns out of one event's details, per event type."""
    f: dict[str, Any] = {"x": to_int(d.get("xLocation")), "y": to_int(d.get("yLocation"))}
    extra: dict[str, Any] = {}
    match kind:
        case "shot" | "blocked_shot":
            f |= {
                "team_id": to_int(d.get("shooterTeamId")),
                "player_id": _pid(d.get("shooter")),
                "secondary_player_id": _pid(d.get("blocker")),
                "goalie_id": _pid(d.get("goalie")),
            }
            extra = {
                "shot_type": to_str(d.get("shotType")),
                "shot_quality": to_str(d.get("shotQuality")),
                "is_goal": to_bool(d.get("isGoal")),
            }
        case "goal":
            assists = [a.id for a in (player_ref(x) for x in d.get("assists") or []) if a]
            props = d.get("properties") or {}
            f |= {
                "team_id": _team_id(d.get("team")),
                "player_id": _pid(d.get("scoredBy")),
                "secondary_player_id": assists[0] if assists else None,
            }
            extra = {
                "goal_id": to_int(d.get("game_goal_id")),
                "assist_ids": assists,
                "power_play": to_bool(props.get("isPowerPlay")),
                "short_handed": to_bool(props.get("isShortHanded")),
                "empty_net": to_bool(props.get("isEmptyNet")),
                "penalty_shot": to_bool(props.get("isPenaltyShot")),
                "game_winning": to_bool(props.get("isGameWinningGoal")),
                "plus_player_ids": [p for p in map(_pid, d.get("plus_players") or []) if p],
                "minus_player_ids": [p for p in map(_pid, d.get("minus_players") or []) if p],
            }
        case "penalty":
            f |= {
                "team_id": _team_id(d.get("againstTeam")),
                "player_id": _pid(d.get("takenBy")),
                "secondary_player_id": _pid(d.get("servedBy")),
            }
            extra = {
                "penalty_id": to_int(d.get("game_penalty_id")),
                "minutes": to_float(d.get("minutes")) or 0.0,
                "description": to_str(d.get("description")),
                "power_play": to_bool(d.get("isPowerPlay")),
                "bench": to_bool(d.get("isBench")),
            }
        case "faceoff":
            home_win = to_bool(d.get("homeWin"))
            home_pid, away_pid = _pid(d.get("homePlayer")), _pid(d.get("visitingPlayer"))
            f |= {
                "team_id": home_team_id if home_win else away_team_id,
                "player_id": home_pid if home_win else away_pid,
                "secondary_player_id": away_pid if home_win else home_pid,
            }
            extra = {"home_win": home_win}
        case "hit":
            f |= {
                "team_id": to_int(d.get("teamId")),
                "player_id": _pid(d.get("player")),
                "secondary_player_id": _pid(d.get("onPlayer")),
            }
        case "goalie_change":
            coming_in, going_out = _pid(d.get("goalieComingIn")), _pid(d.get("goalieGoingOut"))
            f |= {
                "team_id": to_int(d.get("team_id")),
                "player_id": coming_in,
                "secondary_player_id": going_out,
            }
            # A change with nobody coming in means the net is now empty (goalie pulled).
            extra = {"empty_net": coming_in is None and going_out is not None}
        case "shootout":
            f |= {
                "team_id": _team_id(d.get("shooterTeam")),
                "player_id": _pid(d.get("shooter")),
                "goalie_id": _pid(d.get("goalie")),
            }
            extra = {
                "is_goal": to_bool(d.get("isGoal")),
                "game_winning": to_bool(d.get("isGameWinningGoal")),
            }
        case _:
            extra = {"raw": d}
    f["details"] = extra
    return f


def play_by_play(
    payload: list[dict[str, Any]],
    home_team_id: int | None = None,
    away_team_id: int | None = None,
) -> list[PlayEvent]:
    """Normalize the play-by-play list.

    ``home_team_id``/``away_team_id`` are needed to attribute faceoff wins to a team.
    """
    events: list[PlayEvent] = []
    seen: Counter[str] = Counter()
    for seq, raw in enumerate(payload or []):
        kind = raw.get("event") or "unknown"
        d = raw.get("details") or {}
        fields = _event_fields(kind, d, home_team_id, away_team_id)
        period = d.get("period")
        number = period_number(period)
        label = period_label(period) if period else ("SO" if kind == "shootout" else None)
        seconds = clock_to_seconds(d.get("time"))

        if kind == "goal" and fields["details"].get("goal_id"):
            base = f"goal:{fields['details']['goal_id']}"
        elif kind == "penalty" and fields["details"].get("penalty_id"):
            base = f"penalty:{fields['details']['penalty_id']}"
        else:
            base = ":".join(
                str(v)
                for v in (
                    kind,
                    number if number is not None else label,
                    seconds,
                    fields.get("team_id"),
                    fields.get("player_id"),
                    fields.get("secondary_player_id"),
                )
            )
        seen[base] += 1
        key = base if seen[base] == 1 else f"{base}#{seen[base]}"

        events.append(
            PlayEvent(
                key=key,
                seq=seq,
                type=kind,
                period=number,
                period_label=label,
                period_seconds=seconds,
                **fields,
            )
        )
    return events


# ---------------------------------------------------------------------------
# Standings & stats tables (statviewfeed)
# ---------------------------------------------------------------------------


def standings(
    payload: Any,
    special_payload: Any = None,
    team_ids_by_code: dict[str, int] | None = None,
) -> list[StandingRow]:
    """Normalize the ``teams`` view. Each section is one group (conference, or the league).

    ``special_payload`` is the same view with ``special=true`` (OT/SO and special teams);
    its rows are merged in by team code.
    """
    lookup = team_ids_by_code or {}
    special = {row.get("team_code"): row for _, _, row, _ in iter_section_rows(special_payload)}
    out = []
    for index, _title, row, prop in iter_section_rows(payload):
        clinch, name = split_clinch_marker(row.get("name") or "")
        code = row.get("team_code") or ""
        link = (prop.get("team_code") or prop.get("name") or {}).get("teamLink")
        out.append(
            StandingRow(
                team_id=to_int(link) or lookup.get(code),
                team_code=code,
                team_name=name,
                clinch=clinch,
                group_index=index,
                rank=to_int(row.get("rank")),
                overall_rank=to_int(row.get("overall_rank")),
                games_played=to_int(row.get("games_played")) or 0,
                regulation_wins=to_int(row.get("regulation_wins")) or 0,
                non_regulation_wins=to_int(row.get("non_reg_wins")) or 0,
                regulation_losses=to_int(row.get("losses")) or 0,
                non_regulation_losses=to_int(row.get("non_reg_losses")) or 0,
                points=to_int(row.get("points")) or 0,
                goals_for=to_int(row.get("goals_for")) or 0,
                goals_against=to_int(row.get("goals_against")) or 0,
                points_pct=to_float(row.get("percentage")),
                streak=to_str(row.get("streak_wl")),
                games_remaining=to_int(row.get("games_remaining")),
                **_special_fields(special.get(code)),
            )
        )
    return out


def _special_fields(row: dict[str, Any] | None) -> dict[str, Any]:
    if not row:
        return {}
    return {
        "ot_wins": to_int(row.get("ot_wins")),
        "ot_losses": to_int(row.get("ot_losses")),
        "shootout_wins": to_int(row.get("shootout_wins")),
        "shootout_losses": to_int(row.get("shootout_losses")),
        "power_play_goals": to_int(row.get("power_play_goals")),
        "power_play_opportunities": to_int(row.get("power_plays")),
        "power_play_pct": to_float(row.get("power_play_pct")),
        "power_play_goals_against": to_int(row.get("power_play_goals_against")),
        "times_short_handed": to_int(row.get("times_short_handed")),
        "penalty_kill_pct": to_float(row.get("penalty_kill_pct")),
        "short_handed_goals_for": to_int(row.get("short_handed_goals_for")),
        "short_handed_goals_against": to_int(row.get("short_handed_goals_against")),
    }


_SKATER_FIELDS = {
    "player_id", "name", "team_code", "position", "rookie", "active", "games_played", "goals",
    "assists", "points", "plus_minus", "penalty_minutes", "shots", "shooting_percentage",
    "power_play_goals", "power_play_assists", "short_handed_goals", "short_handed_assists",
    "game_winning_goals", "hits", "shots_blocked_by_player", "faceoff_wins", "faceoff_attempts",
    "ice_time_per_game_avg", "rank",
}  # fmt: skip


def skater_stats(payload: Any, expanded_payload: Any = None) -> list[SkaterSeasonLine]:
    """Normalize skater season rows; ``expanded_payload`` (statsType=expanded) adds GWG,
    first/insurance/OT/empty-net goals and shootout columns, merged by player id."""
    expanded = {row.get("player_id"): row for _, _, row, _ in iter_section_rows(expanded_payload)}
    out = []
    for _, _, base_row, _ in iter_section_rows(payload):
        row = {**expanded.get(base_row.get("player_id"), {}), **base_row}
        out.append(
            SkaterSeasonLine(
                player_id=to_int(row.get("player_id")),
                name=row.get("name") or "",
                team_code=to_str(row.get("team_code")),
                position=to_str(row.get("position")),
                rookie=to_bool(row.get("rookie")),
                active=to_bool(row.get("active")),
                games_played=to_int(row.get("games_played")) or 0,
                goals=to_int(row.get("goals")) or 0,
                assists=to_int(row.get("assists")) or 0,
                points=to_int(row.get("points")) or 0,
                plus_minus=to_int(row.get("plus_minus")) or 0,
                penalty_minutes=to_int(row.get("penalty_minutes")) or 0,
                shots=to_int(row.get("shots")) or 0,
                shooting_pct=to_float(row.get("shooting_percentage")),
                power_play_goals=to_int(row.get("power_play_goals")) or 0,
                power_play_assists=to_int(row.get("power_play_assists")) or 0,
                short_handed_goals=to_int(row.get("short_handed_goals")) or 0,
                short_handed_assists=to_int(row.get("short_handed_assists")) or 0,
                game_winning_goals=to_int(row.get("game_winning_goals")),
                hits=to_int(row.get("hits")),
                blocked_shots=to_int(row.get("shots_blocked_by_player")),
                faceoff_wins=to_int(row.get("faceoff_wins")),
                faceoff_attempts=to_int(row.get("faceoff_attempts")),
                toi_per_game=to_str(row.get("ice_time_per_game_avg")),
                extra={k: clean_value(v) for k, v in row.items() if k not in _SKATER_FIELDS},
            )
        )
    return out


_GOALIE_FIELDS = {
    "player_id", "name", "team_code", "rookie", "active", "games_played", "minutes_played",
    "wins", "losses", "ot_losses", "shootout_losses", "shots", "saves", "goals_against",
    "save_percentage", "goals_against_average", "shutouts", "rank",
}  # fmt: skip


def goalie_stats(payload: Any) -> list[GoalieSeasonLine]:
    out = []
    for _, _, row, _ in iter_section_rows(payload):
        minutes = clock_to_seconds(row.get("minutes_played"))
        out.append(
            GoalieSeasonLine(
                player_id=to_int(row.get("player_id")),
                name=row.get("name") or "",
                team_code=to_str(row.get("team_code")),
                rookie=to_bool(row.get("rookie")),
                active=to_bool(row.get("active")),
                games_played=to_int(row.get("games_played")) or 0,
                # "291:58" is minutes:seconds; clock_to_seconds reads it as MM:SS.
                minutes=minutes // 60 if minutes is not None else None,
                wins=to_int(row.get("wins")) or 0,
                losses=to_int(row.get("losses")) or 0,
                ot_losses=to_int(row.get("ot_losses")) or 0,
                shootout_losses=to_int(row.get("shootout_losses")) or 0,
                shots_against=to_int(row.get("shots")) or 0,
                saves=to_int(row.get("saves")) or 0,
                goals_against=to_int(row.get("goals_against")) or 0,
                save_pct=to_float(row.get("save_percentage")),
                gaa=to_float(row.get("goals_against_average")),
                shutouts=to_int(row.get("shutouts")) or 0,
                extra={k: clean_value(v) for k, v in row.items() if k not in _GOALIE_FIELDS},
            )
        )
    return out


# ---------------------------------------------------------------------------
# Player profile (statviewfeed view=player)
# ---------------------------------------------------------------------------

_INT_RE = re.compile(r"^-?\d+$")
_FLOAT_RE = re.compile(r"^-?\d*\.\d+$")


def clean_value(value: Any) -> Any:
    """Convert numeric-looking strings to numbers; leave everything else alone."""
    if isinstance(value, str):
        text = value.strip()
        if _INT_RE.match(text):
            return int(text)
        if _FLOAT_RE.match(text):
            return float(text)
        return text
    return value


def _clean_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: clean_value(v) for k, v in row.items()}


def _career_sections(payload: Any) -> dict[str, tuple[list[dict], dict | None]]:
    """Split career tables into {"Regular Season": (rows, total), "Playoffs": (rows, total)}."""
    out: dict[str, tuple[list[dict], dict | None]] = {}
    for block in payload or []:
        for section in block.get("sections") or []:
            rows, total = [], None
            for item in section.get("data") or []:
                row = _clean_row(item.get("row") or {})
                if row.get("season_name") == "Total":
                    total = row
                else:
                    rows.append(row)
            out[section.get("title") or ""] = (rows, total)
    return out


def player_profile(payload: dict[str, Any]) -> PlayerProfile:
    info = payload.get("info") or {}
    recent = info.get("mostRecentTeam") if isinstance(info.get("mostRecentTeam"), dict) else {}
    nationality = info.get("nationality")
    position = to_str(info.get("position"))
    bio = PlayerBio(
        id=to_int(info.get("playerId")),
        first_name=info.get("firstName") or "",
        last_name=info.get("lastName") or "",
        jersey=to_int(info.get("jerseyNumber")) or to_int(recent.get("jerseyNumber")),
        position=position,
        player_type="goalie" if info.get("playerType") == "goalie" or position == "G" else "skater",
        shoots=to_str(info.get("shoots")),
        catches=to_str(info.get("catches")),
        height=to_str(info.get("height")),
        weight=to_int(info.get("weight")) or None,
        birth_date=to_date(info.get("birthDate")),
        birthplace=to_str(info.get("birthPlace")),
        nationality=to_str(nationality.get("name") if isinstance(nationality, dict) else None),
        headshot_url=to_str(info.get("profileImage")),
        team_name=to_str(recent.get("teamName")) or to_str(info.get("teamName")),
        team_logo_url=to_str(recent.get("teamLogo")) or to_str(info.get("teamImage")),
        bio_html=to_str(info.get("bio")),
    )

    career = _career_sections(payload.get("careerStats"))
    regular, regular_total = career.get("Regular Season", ([], None))
    playoffs, playoffs_total = career.get("Playoffs", ([], None))

    game_log = []
    for _, _, row, prop in iter_section_rows(payload.get("gameByGame")):
        entry = _clean_row(row)
        entry["game_id"] = to_int((prop.get("game") or {}).get("gameLink"))
        game_log.append(entry)

    draft = [_clean_row(row) for _, _, row, _ in iter_section_rows(payload.get("draftInfo"))]
    totals = payload.get("gameByGameTotals")

    return PlayerProfile(
        bio=bio,
        season_id=to_int(payload.get("seasonId")),
        career_regular=regular,
        career_regular_total=regular_total,
        career_playoffs=playoffs,
        career_playoffs_total=playoffs_total,
        game_log=game_log,
        game_log_totals=_clean_row(totals) if isinstance(totals, dict) else None,
        seasons=[s for s in payload.get("seasons") or [] if isinstance(s, dict)],
        draft=[d for d in draft if any(v not in ("", None) for v in d.values())],
    )


def search_person(payload: Any) -> list[dict[str, Any]]:
    """Normalize ``searchperson`` results to ``[{player_id, name, team, birth_date}]``."""
    out = []
    for _, title, row, prop in iter_section_rows(payload):
        if title == "num_results":
            continue
        link = (prop.get("player") or {}).get("playerLinkSearch")
        if not link:
            continue
        out.append(
            {
                "player_id": to_int(link),
                "name": to_str(row.get("player")),
                "team": to_str(row.get("currentteam")),
                "birth_date": to_str(row.get("birthdate")),
            }
        )
    return out
