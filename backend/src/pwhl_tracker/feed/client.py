"""Async HTTP client for the HockeyTech / LeagueStat feed used by thepwhl.com.

Two feed families live behind one URL:

* ``feed=modulekit&fmt=json`` – plain JSON wrapped in ``{"SiteKit": {...}}``
* ``feed=statviewfeed`` – JSON wrapped in ``( ... )`` (JSONP without a callback name)

Each ``get_*`` method returns normalized models; ``raw_modulekit`` / ``raw_statview``
return decoded JSON for anything not yet modelled (and for recording fixtures).
"""

import asyncio
import logging
from typing import Any, Self

import httpx

from ..config import Settings, get_settings
from . import normalize
from .awards import AWARDS_URL, parse_awards_page
from .models import (
    AwardEntry,
    BoxScore,
    Game,
    GoalieSeasonLine,
    LiveGameState,
    PlayerProfile,
    PlayEvent,
    Season,
    SkaterSeasonLine,
    StandingRow,
    Team,
)
from .parse import unwrap_jsonp

log = logging.getLogger(__name__)


class FeedError(RuntimeError):
    pass


class HockeyTechClient:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._http = httpx.AsyncClient(
            timeout=self.settings.feed_timeout_seconds,
            headers={"User-Agent": self.settings.feed_user_agent},
            transport=transport,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    # -- transport -----------------------------------------------------------------

    async def _get_text(self, params: dict[str, Any]) -> str:
        s = self.settings
        query = {"key": s.feed_key, "client_code": s.feed_client_code}
        query |= {k: str(v) for k, v in params.items() if v is not None}
        last_exc: Exception | None = None
        for attempt in range(1, s.feed_max_retries + 1):
            try:
                response = await self._http.get(s.feed_base_url, params=query)
                if response.status_code >= 500:
                    raise FeedError(f"feed returned HTTP {response.status_code}")
                response.raise_for_status()
                return response.text
            except (httpx.TransportError, FeedError) as exc:
                last_exc = exc
                if attempt < s.feed_max_retries:
                    delay = 0.5 * 2 ** (attempt - 1)
                    log.warning("feed request failed (%s), retrying in %.1fs", exc, delay)
                    await asyncio.sleep(delay)
        raise FeedError(f"feed request failed after {s.feed_max_retries} attempts") from last_exc

    async def raw_modulekit(self, view: str, **params: Any) -> dict[str, Any]:
        text = await self._get_text({"feed": "modulekit", "fmt": "json", "view": view, **params})
        data = unwrap_jsonp(text)
        if not isinstance(data, dict) or "SiteKit" not in data:
            raise FeedError(f"unexpected modulekit response for view={view}: {text[:200]!r}")
        return data

    async def raw_statview(self, view: str, **params: Any) -> Any:
        s = self.settings
        base = {"feed": "statviewfeed", "view": view, "league_id": s.feed_league_id,
                "lang": s.feed_lang, "site_id": 0}  # fmt: skip
        text = await self._get_text(base | params)
        try:
            return unwrap_jsonp(text)
        except ValueError as exc:
            # Errors come back as plain text, e.g. "Invalid game_id".
            raise FeedError(f"statview view={view} returned non-JSON: {text[:200]!r}") from exc

    # -- reference data --------------------------------------------------------------

    async def get_seasons(self) -> list[Season]:
        return normalize.seasons(await self.raw_modulekit("seasons"))

    async def get_teams(self, season_id: int) -> list[Team]:
        return normalize.teams(await self.raw_modulekit("teamsbyseason", season_id=season_id))

    async def get_current_season_id(self) -> int:
        data = await self.raw_statview("bootstrap")
        return int(data["current_season_id"])

    # -- games -----------------------------------------------------------------------

    async def get_schedule(self, season_id: int) -> list[Game]:
        return normalize.schedule(await self.raw_modulekit("schedule", season_id=season_id))

    async def get_scorebar(self, days_back: int = 1, days_ahead: int = 1) -> list[LiveGameState]:
        # NB: passing division_id=-1 makes the scorebar return nothing, so we never send it.
        data = await self.raw_modulekit(
            "scorebar", numberofdaysback=days_back, numberofdaysahead=days_ahead, limit=100
        )
        return normalize.scorebar(data)

    async def get_box_score(self, game_id: int) -> BoxScore:
        return normalize.box_score(await self.raw_statview("gameSummary", game_id=game_id))

    async def get_play_by_play(
        self, game_id: int, home_team_id: int | None = None, away_team_id: int | None = None
    ) -> list[PlayEvent]:
        data = await self.raw_statview("gameCenterPlayByPlay", game_id=game_id)
        return normalize.play_by_play(data, home_team_id, away_team_id)

    async def get_preview(self, game_id: int) -> dict[str, Any]:
        """Pregame preview. Kept as raw JSON; it is display-only."""
        return await self.raw_statview("gameCenterPreview", game_id=game_id)

    # -- standings & stats -----------------------------------------------------------

    async def get_standings(self, season_id: int) -> list[StandingRow]:
        common = {"groupTeamsBy": "division", "context": "overall", "season": season_id,
                  "division": -1, "sort": "points"}  # fmt: skip
        base = await self.raw_statview("teams", statsType="standard", **common)
        special = await self.raw_statview("teams", special="true", **common)
        return normalize.standings(base, special)

    async def get_skater_stats(
        self, season_id: int, *, team: str | int = "all", rookies: bool = False, limit: int = 1000
    ) -> list[SkaterSeasonLine]:
        common = {"season": season_id, "division": -1, "team": team, "position": "skaters",
                  "rookies": int(rookies), "rosterstatus": "undefined", "first": 0,
                  "limit": limit, "sort": "points"}  # fmt: skip
        standard = await self.raw_statview("players", statsType="standard", **common)
        expanded = await self.raw_statview("players", statsType="expanded", **common)
        return normalize.skater_stats(standard, expanded)

    async def get_goalie_stats(
        self, season_id: int, *, team: str | int = "all", rookies: bool = False, limit: int = 200
    ) -> list[GoalieSeasonLine]:
        data = await self.raw_statview(
            "players", season=season_id, division=-1, team=team, position="goalies",
            rookies=int(rookies), statsType="standard", rosterstatus="undefined",
            first=0, limit=limit, sort="gaa", qualified="all",
        )  # fmt: skip
        return normalize.goalie_stats(data)

    # -- players -----------------------------------------------------------------------

    async def get_player_profile(self, player_id: int, season_id: int) -> PlayerProfile:
        """Bio, career by season and the game log for ``season_id``."""
        data = await self.raw_statview(
            "player", player_id=player_id, season_id=season_id, statsType="standard"
        )
        if not isinstance(data, dict) or not (data.get("info") or {}).get("playerId"):
            raise FeedError(f"no player profile for player_id={player_id}")
        return normalize.player_profile(data)

    async def search_person(self, name: str, limit: int = 10) -> list[dict[str, Any]]:
        data = await self.raw_statview("searchperson", search_name=name, first=0, limit=limit)
        return normalize.search_person(data)

    # -- thepwhl.com -------------------------------------------------------------------

    async def get_awards(self) -> list[AwardEntry]:
        """Award winners/finalists from thepwhl.com (not part of the HockeyTech feed)."""
        response = await self._http.get(AWARDS_URL, follow_redirects=True)
        response.raise_for_status()
        return parse_awards_page(response.text)
