"""API endpoint tests against a fixture-seeded database (no network)."""

import pytest
from fastapi.testclient import TestClient

from pwhl_tracker.api.main import create_app


@pytest.fixture
def client(settings, fake_feed, seeded_db):
    with TestClient(create_app(settings, feed=fake_feed)) as c:
        yield c


def test_health_and_meta(client):
    assert client.get("/healthz").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["season_id"] == 11
    assert len(meta["teams"]) == 12
    assert {t["conference"] for t in meta["teams"]} == {"Eastern Conference", "Western Conference"}
    assert next(s for s in meta["seasons"] if s["id"] == 11)["loaded"] is True


def test_news_is_empty_but_present(client):
    assert client.get("/api/news").json() == {"total": 0, "limit": 20, "offset": 0, "items": []}


def test_scores_respect_viewer_time_zone(client):
    # Game 400 starts 22:00 ET Dec 29 = 03:00 UTC Dec 30.
    et = client.get("/api/scores", params={"date": "2026-12-29"}).json()
    assert {g["id"] for g in et["games"]} == {399, 400}
    london = client.get("/api/scores", params={"date": "2026-12-30", "tz": "Europe/London"}).json()
    assert 400 in {g["id"] for g in london["games"]}
    assert client.get("/api/scores", params={"tz": "Not/AZone"}).status_code == 400


def test_final_score_card(client):
    games = client.get("/api/scores", params={"date": "2026-12-29"}).json()["games"]
    card = next(g for g in games if g["id"] == 400)
    assert card["status"] == "final" and card["final_type"] == "REG"
    assert card["official"] is True
    assert (card["home"]["team"]["code"], card["home"]["score"]) == ("VGS", 4)
    assert card["home"]["record"]["display"].count("-") == 3
    assert card["shots"] == {"home": 28, "away": 34}
    assert len(card["three_stars"]) == 3
    assert {d["decision"] for d in card["goalie_decisions"]} == {"W", "L"}


def test_scheduled_card_has_preview_flag(client):
    calendar = client.get("/api/scores/calendar").json()["days"]
    upcoming_day = next(d["date"] for d in calendar if d["final"] == 0)
    games = client.get("/api/scores", params={"date": upcoming_day}).json()["games"]
    assert games and all(g["has_preview"] and g["home"]["score"] is None for g in games)


def test_boxscore_plays_and_live(client):
    box = client.get("/api/games/400/boxscore").json()
    assert box["boxscore"]["home"]["goals"] == 4
    assert client.get("/api/games/402/boxscore").status_code == 404
    assert client.get("/api/games/999999").status_code == 404

    plays = client.get("/api/games/400/plays", params={"after_seq": 179}).json()["events"]
    assert [e["seq"] for e in plays] == [180, 181, 182]
    assert all(e["players"] for e in plays if e["player_id"])
    goals = [e for e in client.get("/api/games/400/plays").json()["events"] if e["type"] == "goal"]
    assert all(len(g["players"]["assists"]) == len(g["details"]["assist_ids"]) for g in goals)

    live = client.get("/api/games/400/live").json()
    assert live["strength"] == "5v5" and live["last_seq"] == 182
    assert live["rink"]["width"] == 600 and len(live["recent_events"]) == 50


def test_preview_route(client, seeded_db):
    assert client.get("/api/games/402/preview").status_code == 404
    seeded_db.execute(
        "INSERT INTO game_previews (game_id, payload, fetched_at) VALUES (402, '{\"x\":1}', 'now')"
    )
    assert client.get("/api/games/402/preview").json()["preview"] == {"x": 1}


def test_schedule_filters(client):
    days = client.get("/api/schedule", params={"team": 1}).json()["days"]
    games = [g for d in days for g in d["games"]]
    assert games and all(1 in (g["home"]["team"]["id"], g["away"]["team"]["id"]) for g in games)
    assert all(g["status"] != "final" for g in games)
    home = client.get("/api/schedule", params={"team": 1, "home_away": "home"}).json()["days"]
    assert all(g["home"]["team"]["id"] == 1 for d in home for g in d["games"])
    finals = client.get("/api/schedule", params={"status": "final"}).json()["days"]
    assert sum(len(d["games"]) for d in finals) == 38


def test_standings_playoff_positions(client):
    body = client.get("/api/standings").json()
    assert [g["name"] for g in body["groups"]] == ["Eastern Conference", "Western Conference"]
    for group in body["groups"]:
        flags = [t["in_playoff_position"] for t in group["teams"]]
        assert flags == [True] * 4 + [False] * 2
        assert all(t["power_play_pct"] is not None for t in group["teams"])


def test_skater_stats_filters(client):
    rows = client.get("/api/stats/skaters", params={"limit": 5}).json()["rows"]
    assert [r["points"] for r in rows] == sorted((r["points"] for r in rows), reverse=True)
    d = client.get("/api/stats/skaters", params={"position": "D"}).json()
    assert d["rows"] and all(r["position"] in ("D", "LD", "RD") for r in d["rows"])
    by_goals = client.get("/api/stats/skaters", params={"sort": "goals", "order": "asc"}).json()
    goals = [r["goals"] for r in by_goals["rows"]]
    assert goals == sorted(goals)
    # Unknown sort keys fall back to points instead of reaching SQL.
    assert client.get("/api/stats/skaters", params={"sort": "1;drop"}).status_code == 200


def test_skater_splits(client):
    body = client.get("/api/stats/skaters", params={"home_away": "home"}).json()
    assert body["split"]["home_away"] == "home"
    assert body["rows"] and all(r["games_played"] >= 1 for r in body["rows"])
    last1 = client.get("/api/stats/skaters", params={"last_n": 1}).json()["rows"]
    assert all(r["games_played"] == 1 for r in last1)


def test_goalie_stats(client):
    rows = client.get("/api/stats/goalies", params={"sort": "gaa"}).json()["rows"]
    gaas = [r["gaa"] for r in rows if r["gaa"] is not None]
    assert gaas == sorted(gaas)  # GAA defaults to ascending
    split = client.get("/api/stats/goalies", params={"opponent": 4}).json()
    assert split["split"] and all(r["games_played"] >= 1 for r in split["rows"])


def test_player_pages_use_cache(client, fake_feed):
    summary = client.get("/api/players/64").json()
    assert summary["bio"]["player_type"] == "goalie"
    assert summary["career"]["playoffs"] is not None
    assert len(summary["last_games"]) <= 5
    calls = [c for c in fake_feed.calls if c[0] == "profile"]
    client.get("/api/players/64/stats")
    assert [c for c in fake_feed.calls if c[0] == "profile"] == calls  # served from cache

    stats = client.get("/api/players/34/stats", params={"season": 8}).json()
    assert stats["season_id"] == 8 and len(stats["game_log"]) == 30
    assert client.get("/api/players/123456").status_code == 404


def test_player_awards(client):
    awards = client.get("/api/players/100/awards").json()["awards"]
    assert ("Billie Jean King MVP", "2024", "winner") in {
        (a["award"], a["season_label"], a["result"]) for a in awards
    }


def test_cache_headers(client):
    assert client.get("/api/standings").headers["cache-control"] == "public, max-age=120"
    assert "max-age=3600" in client.get("/api/games/400/boxscore").headers["cache-control"]


def test_unofficial_final_and_intermission_cards(client, seeded_db):
    seeded_db.execute("UPDATE games SET status_code=3, status_text='Unofficial Final' WHERE id=400")
    seeded_db.execute(
        """UPDATE games SET status='live', status_code=2, period=1, clock_seconds=0,
             intermission=1 WHERE id=399"""
    )
    games = {
        g["id"]: g for g in client.get("/api/scores", params={"date": "2026-12-29"}).json()["games"]
    }
    assert games[400]["status"] == "final" and games[400]["official"] is False
    assert games[399]["intermission"] is True and games[399]["official"] is None
