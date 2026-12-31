"""Normalized domain models produced from HockeyTech feed payloads.

These are the shapes the rest of the backend (storage, API) works with. They are
deliberately independent of the feed's field names so a feed change only touches
``normalize.py``.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field

SeasonKind = Literal["regular", "playoff", "preseason"]


class GameStatus(StrEnum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINAL = "final"
    UNKNOWN = "unknown"


class Season(BaseModel):
    id: int
    name: str
    short_name: str | None = None
    kind: SeasonKind
    start_date: date | None = None
    end_date: date | None = None


class Team(BaseModel):
    id: int
    code: str
    name: str
    city: str | None = None
    nickname: str | None = None
    logo_url: str | None = None
    # HockeyTech calls these divisions; from 2026-27 they are the two conferences.
    division_id: int | None = None
    division_name: str | None = None


class PlayerRef(BaseModel):
    id: int
    first_name: str | None = None
    last_name: str | None = None
    jersey: int | None = None
    position: str | None = None


class Game(BaseModel):
    """A game as it appears on the schedule (also carries the latest known score/state)."""

    id: int
    season_id: int
    game_number: int | None = None
    start_time: datetime | None = Field(None, description="Timezone-aware scheduled start")
    time_tbd: bool = False
    home_team_id: int
    away_team_id: int
    home_score: int | None = None
    away_score: int | None = None
    status: GameStatus
    status_code: int | None = None
    status_text: str | None = None
    period: int | None = None
    overtime: bool = False
    shootout: bool = False
    venue: str | None = None
    attendance: int | None = None
    broadcasters: list[str] = Field(default_factory=list)
    last_modified: datetime | None = None


class LiveGameState(BaseModel):
    """Fast-changing state for a game, from the scorebar."""

    id: int
    season_id: int
    start_time: datetime | None = None
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int
    status: GameStatus
    status_code: int | None = None
    status_text: str | None = None
    period: int | None = None
    period_label: str | None = None
    clock_seconds: int | None = None
    intermission: bool = False


class PeriodScore(BaseModel):
    period: int
    label: str
    home_goals: int = 0
    home_shots: int = 0
    away_goals: int = 0
    away_shots: int = 0


class SkaterGameLine(BaseModel):
    player: PlayerRef
    starting: bool = False
    goals: int = 0
    assists: int = 0
    points: int = 0
    penalty_minutes: int = 0
    plus_minus: int = 0
    shots: int = 0
    hits: int = 0
    blocked_shots: int = 0
    faceoff_wins: int = 0
    faceoff_attempts: int = 0
    toi_seconds: int | None = None


class GoalieGameLine(BaseModel):
    player: PlayerRef
    starting: bool = False
    shots_against: int = 0
    goals_against: int = 0
    saves: int = 0
    toi_seconds: int | None = None
    decision: str | None = Field(None, description="W, L, OTL or SOL for the goalie of record")


class TeamBox(BaseModel):
    team_id: int
    goals: int = 0
    shots: int = 0
    hits: int = 0
    power_play_goals: int = 0
    power_play_opportunities: int = 0
    penalty_minutes: int | None = None
    faceoff_wins: int = 0
    faceoff_attempts: int = 0
    skaters: list[SkaterGameLine] = Field(default_factory=list)
    goalies: list[GoalieGameLine] = Field(default_factory=list)
    coaches: list[dict[str, Any]] = Field(default_factory=list)


class GoalSummary(BaseModel):
    id: int | None = None
    period: int
    period_seconds: int | None = None
    team_id: int
    scorer: PlayerRef
    assists: list[PlayerRef] = Field(default_factory=list)
    power_play: bool = False
    short_handed: bool = False
    empty_net: bool = False
    penalty_shot: bool = False
    game_winning: bool = False


class PenaltySummary(BaseModel):
    id: int | None = None
    period: int
    period_seconds: int | None = None
    team_id: int
    player: PlayerRef | None = None
    served_by: PlayerRef | None = None
    minutes: float = 0
    description: str | None = None


class BoxScore(BaseModel):
    game_id: int
    season_id: int | None = None
    start_time: datetime | None = None
    venue: str | None = None
    attendance: int | None = None
    started: bool = False
    final: bool = False
    status_text: str | None = None
    has_shootout: bool = False
    home: TeamBox
    away: TeamBox
    periods: list[PeriodScore] = Field(default_factory=list)
    goals: list[GoalSummary] = Field(default_factory=list)
    penalties: list[PenaltySummary] = Field(default_factory=list)
    three_stars: list[PlayerRef] = Field(default_factory=list)
    officials: list[dict[str, str]] = Field(default_factory=list)


class PlayEvent(BaseModel):
    """One play-by-play event.

    Coordinates are on the feed's ~600x300 rink grid (centre ice ~ (300, 150)). The feed
    keeps orientation fixed for the whole game: the home team attacks toward low x and
    the visiting team toward high x in every period.
    """

    key: str = Field(description="Stable identity used to diff successive polls")
    seq: int = Field(description="Position in the feed's event list")
    type: str
    period: int | None = None
    period_label: str | None = None
    period_seconds: int | None = Field(None, description="Elapsed time in the period")
    team_id: int | None = None
    player_id: int | None = None
    secondary_player_id: int | None = None
    goalie_id: int | None = None
    x: int | None = None
    y: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class StandingRow(BaseModel):
    team_id: int | None = None
    team_code: str
    team_name: str
    clinch: str | None = Field(None, description="'x' clinched, 'e' eliminated, None otherwise")
    group_index: int = 0
    rank: int | None = None
    overall_rank: int | None = None
    games_played: int = 0
    regulation_wins: int = 0
    non_regulation_wins: int = 0
    regulation_losses: int = 0
    non_regulation_losses: int = 0
    points: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points_pct: float | None = None
    streak: str | None = None
    games_remaining: int | None = None
    # From the special-teams view (merged in when available)
    ot_wins: int | None = None
    ot_losses: int | None = None
    shootout_wins: int | None = None
    shootout_losses: int | None = None
    power_play_goals: int | None = None
    power_play_opportunities: int | None = None
    power_play_pct: float | None = None
    power_play_goals_against: int | None = None
    times_short_handed: int | None = None
    penalty_kill_pct: float | None = None
    short_handed_goals_for: int | None = None
    short_handed_goals_against: int | None = None

    @property
    def wins(self) -> int:
        return self.regulation_wins + self.non_regulation_wins

    @property
    def losses(self) -> int:
        return self.regulation_losses + self.non_regulation_losses


class SkaterSeasonLine(BaseModel):
    player_id: int
    name: str
    team_code: str | None = None
    position: str | None = None
    rookie: bool = False
    active: bool = True
    games_played: int = 0
    goals: int = 0
    assists: int = 0
    points: int = 0
    plus_minus: int = 0
    penalty_minutes: int = 0
    shots: int = 0
    shooting_pct: float | None = None
    power_play_goals: int = 0
    power_play_assists: int = 0
    short_handed_goals: int = 0
    short_handed_assists: int = 0
    game_winning_goals: int | None = None
    hits: int | None = None
    blocked_shots: int | None = None
    faceoff_wins: int | None = None
    faceoff_attempts: int | None = None
    toi_per_game: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class GoalieSeasonLine(BaseModel):
    player_id: int
    name: str
    team_code: str | None = None
    rookie: bool = False
    active: bool = True
    games_played: int = 0
    minutes: int | None = None
    wins: int = 0
    losses: int = 0
    ot_losses: int = 0
    shootout_losses: int = 0
    shots_against: int = 0
    saves: int = 0
    goals_against: int = 0
    save_pct: float | None = None
    gaa: float | None = None
    shutouts: int = 0
    extra: dict[str, Any] = Field(default_factory=dict)


class PlayerBio(BaseModel):
    id: int
    first_name: str
    last_name: str
    jersey: int | None = None
    position: str | None = None
    player_type: Literal["skater", "goalie"] = "skater"
    shoots: str | None = None
    catches: str | None = None
    height: str | None = None
    weight: int | None = None
    birth_date: date | None = None
    birthplace: str | None = None
    nationality: str | None = None
    headshot_url: str | None = None
    team_name: str | None = None
    team_logo_url: str | None = None
    bio_html: str | None = None


class PlayerProfile(BaseModel):
    """Everything thepwhl.com's player page shows, for one season's game log."""

    bio: PlayerBio
    season_id: int | None = Field(None, description="Season the game log belongs to")
    career_regular: list[dict[str, Any]] = Field(default_factory=list)
    career_regular_total: dict[str, Any] | None = None
    career_playoffs: list[dict[str, Any]] = Field(default_factory=list)
    career_playoffs_total: dict[str, Any] | None = None
    game_log: list[dict[str, Any]] = Field(default_factory=list)
    game_log_totals: dict[str, Any] | None = None
    seasons: list[dict[str, Any]] = Field(default_factory=list)
    draft: list[dict[str, Any]] = Field(default_factory=list)


class AwardEntry(BaseModel):
    award: str
    season_label: str = Field(description='As published, e.g. "2025-26" or "2024"')
    result: Literal["winner", "finalist"]
    name: str
    team_code: str | None = None
    player_id: int | None = None
