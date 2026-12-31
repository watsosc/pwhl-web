from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pwhl_tracker import sync
from pwhl_tracker.config import Settings
from pwhl_tracker.db import open_db
from pwhl_tracker.feed import FeedError, normalize
from pwhl_tracker.feed.awards import parse_awards_page
from pwhl_tracker.feed.parse import unwrap_jsonp

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> Any:
    return unwrap_jsonp((FIXTURES / name).read_text())


@pytest.fixture
def load() -> Callable[[str], Any]:
    """Load a recorded feed response (bare JSON or JSONP-wrapped) from tests/fixtures."""
    return _load


@pytest.fixture
def raw() -> Callable[[str], str]:
    def _raw(name: str) -> str:
        return (FIXTURES / name).read_text()

    return _raw


class FakeFeed:
    """Stands in for HockeyTechClient, serving recorded fixtures.

    Detail (box score / play-by-play) exists for games 400, 380 and 368 only; other games
    raise FeedError like an unavailable game would. ``calls`` records method usage.
    """

    DETAIL_GAMES = {400: "400", 380: "380", 368: "368"}

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.scorebar_payload = _load("mk_scorebar.json")
        self.fail: set[str] = set()

    def _call(self, name: str, arg: Any = None) -> None:
        self.calls.append((name, arg))
        if name in self.fail:
            raise FeedError(f"{name} failed (test)")

    async def get_current_season_id(self) -> int:
        self._call("current_season")
        return 11

    async def get_seasons(self):
        self._call("seasons")
        return normalize.seasons(_load("mk_seasons.json"))

    async def get_teams(self, season_id):
        self._call("teams", season_id)
        return normalize.teams(_load("mk_teamsbyseason_11.json"))

    async def get_schedule(self, season_id):
        self._call("schedule", season_id)
        return normalize.schedule(_load("mk_schedule_11.json"))

    async def get_scorebar(self, days_back=1, days_ahead=1):
        self._call("scorebar")
        return normalize.scorebar(self.scorebar_payload)

    async def get_box_score(self, game_id):
        self._call("box_score", game_id)
        if game_id not in self.DETAIL_GAMES:
            raise FeedError(f"no fixture for game {game_id}")
        return normalize.box_score(_load(f"sv_gameSummary_{game_id}.txt"))

    async def get_play_by_play(self, game_id, home_team_id=None, away_team_id=None):
        self._call("play_by_play", game_id)
        name = f"sv_gameCenterPlayByPlay_{game_id}.txt"
        payload = _load(name) if (FIXTURES / name).exists() else []
        return normalize.play_by_play(payload, home_team_id, away_team_id)

    async def get_preview(self, game_id):
        self._call("preview", game_id)
        return {"homeTeam": {"teamInfo": {"id": 1}}, "visitingTeam": {}, "fake": True}

    async def get_standings(self, season_id):
        self._call("standings", season_id)
        return normalize.standings(_load("sv_teams_11.txt"), _load("sv_teams_special_11.txt"))

    async def get_skater_stats(self, season_id, **_):
        self._call("skaters", season_id)
        return normalize.skater_stats(
            _load("sv_players_skaters_11.txt"), _load("sv_players_skaters_expanded_11.txt")
        )

    async def get_goalie_stats(self, season_id, **_):
        self._call("goalies", season_id)
        return normalize.goalie_stats(_load("sv_players_goalies_11.txt"))

    async def get_player_profile(self, player_id, season_id):
        self._call("profile", (player_id, season_id))
        fixtures = {(34, 8): "sv_player_34_8.txt", (64, 11): "sv_player_64_11.txt"}
        if (player_id, season_id) not in fixtures:
            raise FeedError("no profile")
        return normalize.player_profile(_load(fixtures[(player_id, season_id)]))

    async def search_person(self, name, limit=10):
        self._call("search", name)
        hits = normalize.search_person(_load("sv_searchperson_spooner.txt"))
        return [h for h in hits if h["name"] == name]

    async def get_awards(self):
        self._call("awards")
        return parse_awards_page((FIXTURES / "web_awards.html").read_text())

    async def aclose(self) -> None:
        pass


@pytest.fixture
def fake_feed() -> FakeFeed:
    return FakeFeed()


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(database_path=tmp_path / "test.db", run_worker=False)


@pytest.fixture
async def seeded_db(settings, fake_feed, monkeypatch):
    """A database with season 11 loaded from fixtures (3 games have full detail)."""
    monkeypatch.setattr(sync, "BULK_REQUEST_DELAY", 0)
    conn = open_db(settings.database_path)
    await sync.load_season(conn, fake_feed, 11, with_profiles=False)
    await sync.sync_awards(conn, fake_feed)
    fake_feed.calls.clear()
    yield conn
    conn.close()
