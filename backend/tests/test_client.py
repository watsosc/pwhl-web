"""Client tests using a mock transport, plus opt-in live smoke tests (``pytest -m live``)."""

from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from pwhl_tracker.config import Settings
from pwhl_tracker.feed import FeedError, HockeyTechClient


def make_client(handler, **settings) -> HockeyTechClient:
    return HockeyTechClient(
        Settings(feed_max_retries=2, **settings), transport=httpx.MockTransport(handler)
    )


def query(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlparse(str(request.url)).query).items()}


async def test_statview_unwraps_and_sends_common_params(raw):
    seen = {}

    def handler(request):
        seen.update(query(request))
        return httpx.Response(200, text=raw("sv_gameSummary_400.txt"))

    async with make_client(handler) as feed:
        box = await feed.get_box_score(400)

    assert box.game_id == 400
    assert seen["feed"] == "statviewfeed" and seen["view"] == "gameSummary"
    assert seen["client_code"] == "pwhl" and seen["key"] and seen["league_id"] == "1"


async def test_scorebar_never_sends_division_id(raw):
    seen = {}

    def handler(request):
        seen.update(query(request))
        return httpx.Response(200, text=raw("mk_scorebar.json"))

    async with make_client(handler) as feed:
        states = await feed.get_scorebar(2, 3)

    assert states
    assert "division_id" not in seen
    assert (seen["numberofdaysback"], seen["numberofdaysahead"]) == ("2", "3")


async def test_plain_text_error_becomes_feed_error():
    async with make_client(lambda r: httpx.Response(200, text="Invalid game_id")) as feed:
        with pytest.raises(FeedError, match="Invalid game_id"):
            await feed.get_box_score(0)


async def test_retries_server_errors(raw, monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, text=raw("mk_seasons.json"))

    async with make_client(handler) as feed:
        seasons = await feed.get_seasons()
    assert seasons and len(calls) == 2


async def test_gives_up_after_max_retries(monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    async with make_client(lambda r: httpx.Response(502)) as feed:
        with pytest.raises(FeedError):
            await feed.get_seasons()


async def _no_sleep(_seconds):
    return None


@pytest.mark.live
async def test_live_feed_smoke():
    async with HockeyTechClient() as feed:
        season_id = await feed.get_current_season_id()
        assert await feed.get_teams(season_id)
        games = await feed.get_schedule(season_id)
        assert games
        assert await feed.get_standings(season_id)
        await feed.get_scorebar()
