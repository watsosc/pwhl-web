"""Derive the live "rink view" state of a game from its play-by-play events.

Everything here is a pure function of the event list plus the game's period/clock, so
it works the same for in-progress games and for replaying finished ones.

Hockey rules applied (simplified, documented in tests):
* Only penalties flagged ``power_play`` by the feed affect strength (coincidental and
  misconduct penalties don't).
* A power-play goal ends the penalized team's earliest-expiring active minor.
* Double minors are treated as two back-to-back minors; majors are never cut short.
* Regulation is 5v5 minus penalties (floor of 3). Regular-season overtime is 3v3, where
  each penalty instead gives the other team an extra skater (cap 5).
* A goalie change with nobody coming in means that team's net is empty (+1 skater).
"""

from dataclasses import dataclass, field
from typing import Any

REGULATION_PERIOD_SECONDS = 20 * 60
REGULAR_SEASON_OT_SECONDS = 5 * 60


def period_length(period: int, *, playoffs: bool = False) -> int:
    if period <= 3 or playoffs:
        return REGULATION_PERIOD_SECONDS
    return REGULAR_SEASON_OT_SECONDS


def game_seconds(period: int | None, elapsed: int | None) -> int | None:
    """Absolute elapsed seconds. Periods are laid end to end at 20-minute offsets, which
    keeps ordering correct even though regular-season OT is shorter."""
    if period is None or elapsed is None:
        return None
    return (period - 1) * REGULATION_PERIOD_SECONDS + elapsed


@dataclass
class _Penalty:
    team_id: int
    player_id: int | None
    description: str | None
    minutes: float
    start: int
    end: int
    affects_strength: bool
    is_minor: bool
    event_key: str
    period: int | None
    period_seconds: int | None


@dataclass
class LiveState:
    now_seconds: int | None
    home_skaters: int
    away_skaters: int
    home_empty_net: bool
    away_empty_net: bool
    active_penalties: list[dict[str, Any]] = field(default_factory=list)
    last_shot: dict[str, Any] | None = None
    last_goal: dict[str, Any] | None = None

    @property
    def strength(self) -> str:
        return f"{self.home_skaters}v{self.away_skaters}"

    def power_play_team(self, home_team_id: int, away_team_id: int) -> int | None:
        if self.home_skaters > self.away_skaters:
            return home_team_id
        if self.away_skaters > self.home_skaters:
            return away_team_id
        return None


def current_game_seconds(
    events: list[dict[str, Any]],
    period: int | None,
    clock_remaining: int | None,
    *,
    playoffs: bool = False,
    final: bool = False,
) -> int | None:
    """Best estimate of "now" in game seconds.

    Uses the scorebar clock (time remaining) when we have it, otherwise the latest event.
    """
    latest = max(
        (
            s
            for s in (game_seconds(e.get("period"), e.get("period_seconds")) for e in events)
            if s is not None
        ),
        default=None,
    )
    if final:
        return latest
    if period is not None and clock_remaining is not None:
        from_clock = game_seconds(
            period, period_length(period, playoffs=playoffs) - clock_remaining
        )
        return max(from_clock, latest or 0)
    return latest


def compute_live_state(
    events: list[dict[str, Any]],
    *,
    home_team_id: int,
    away_team_id: int,
    period: int | None = None,
    clock_remaining: int | None = None,
    playoffs: bool = False,
    final: bool = False,
) -> LiveState:
    """``events`` are game_events rows (dicts) in feed order with ``details`` decoded."""
    ordered = sorted(events, key=lambda e: e.get("seq", 0))
    now = current_game_seconds(ordered, period, clock_remaining, playoffs=playoffs, final=final)

    penalties: list[_Penalty] = []
    empty_net = {home_team_id: False, away_team_id: False}
    last_shot = last_goal = None

    for e in ordered:
        kind = e.get("type")
        details = e.get("details") or {}
        at = game_seconds(e.get("period"), e.get("period_seconds"))
        if kind == "penalty" and at is not None and e.get("team_id") is not None:
            minutes = float(details.get("minutes") or 0)
            affects = bool(details.get("power_play"))
            chunks = [2.0, 2.0] if minutes == 4 else [minutes]
            start = at
            for chunk in chunks:
                penalties.append(
                    _Penalty(
                        team_id=e["team_id"],
                        player_id=e.get("player_id"),
                        description=details.get("description"),
                        minutes=minutes,
                        start=start,
                        end=start + int(chunk * 60),
                        affects_strength=affects,
                        is_minor=chunk == 2.0,
                        event_key=e["key"],
                        period=e.get("period"),
                        period_seconds=e.get("period_seconds"),
                    )
                )
                start += int(chunk * 60)
        elif kind == "goal":
            last_goal = e
            if at is not None and details.get("power_play"):
                scorer_team = e.get("team_id")
                active_minors = [
                    p
                    for p in penalties
                    if p.team_id != scorer_team
                    and p.affects_strength
                    and p.is_minor
                    and p.start <= at < p.end
                ]
                if active_minors:
                    first = min(active_minors, key=lambda p: p.end)
                    first.end = at
            if e.get("x") is not None:
                last_shot = e
        elif kind == "shot" and e.get("x") is not None:
            last_shot = e
        elif kind == "goalie_change" and e.get("team_id") in empty_net:
            empty_net[e["team_id"]] = e.get("player_id") is None

    active = [p for p in penalties if now is not None and p.start <= now < p.end]
    strength_penalties = {
        team: sum(1 for p in active if p.affects_strength and p.team_id == team)
        for team in (home_team_id, away_team_id)
    }
    current_period = period or max((e.get("period") or 0 for e in ordered), default=1) or 1
    three_on_three = current_period > 3 and not playoffs
    if three_on_three:
        home = 3 + strength_penalties[away_team_id]
        away = 3 + strength_penalties[home_team_id]
        home, away = min(home, 5), min(away, 5)
    else:
        home = max(3, 5 - strength_penalties[home_team_id])
        away = max(3, 5 - strength_penalties[away_team_id])

    # Once the game is over nobody is in the box and nets don't matter.
    if final:
        active, home, away = [], 5, 5
        empty_net = {home_team_id: False, away_team_id: False}

    return LiveState(
        now_seconds=now,
        home_skaters=home + int(empty_net[home_team_id]),
        away_skaters=away + int(empty_net[away_team_id]),
        home_empty_net=empty_net[home_team_id],
        away_empty_net=empty_net[away_team_id],
        active_penalties=[
            {
                "team_id": p.team_id,
                "player_id": p.player_id,
                "description": p.description,
                "minutes": p.minutes,
                "affects_strength": p.affects_strength,
                "period": p.period,
                "period_seconds": p.period_seconds,
                "remaining_seconds": p.end - now if now is not None else None,
                "event_key": p.event_key,
            }
            for p in sorted(active, key=lambda p: p.end)
        ],
        last_shot=last_shot,
        last_goal=last_goal,
    )
