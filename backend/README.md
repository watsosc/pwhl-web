# PWHL Tracker – backend

Python service that ingests PWHL data from the HockeyTech/LeagueStat feed (the same
feed thepwhl.com uses) and serves the API for the News, Scores, Schedule, Stats and
Standings tabs.

## Layout

```
src/pwhl_tracker/
  config.py        settings from PWHL_* env vars
  feed/
    client.py      async HTTP client (retries, JSONP unwrapping)
    parse.py       pure helpers for the feed's loose types
    normalize.py   raw payload -> models
    models.py      normalized domain models
    cli.py         `pwhl-feed` developer CLI
  api/main.py      FastAPI app (health only so far)
tests/
  fixtures/        recorded real feed responses
```

## Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pytest              # offline tests against recorded fixtures
uv run pytest -m live      # smoke test against the real feed
uv run ruff check . && uv run ruff format .

uv run pwhl-feed seasons
uv run pwhl-feed scorebar --days-back 1 --days-ahead 1
uv run pwhl-feed boxscore 400
uv run pwhl-feed plays 400
uv run pwhl-feed standings 11

uv run uvicorn pwhl_tracker.api.main:app --reload   # http://localhost:8000/healthz
```

Build the container with `docker build -t pwhl-backend .`. It listens on `$PORT`
(default 8080).

## What we know about the feed

Base URL `https://lscluster.hockeytech.com/feed/index.php` with `key` + `client_code=pwhl`.

| Data | Request | Notes |
|---|---|---|
| Seasons | `feed=modulekit&view=seasons` | has playoff flag and start/end dates |
| Teams + conference | `feed=modulekit&view=teamsbyseason&season_id=` | "division" = conference from 2026-27 |
| Full schedule | `feed=modulekit&view=schedule&season_id=` | team ids, ISO start, status, OT/SO, `last_modified` |
| Live ticker | `feed=modulekit&view=scorebar&numberofdaysback=&numberofdaysahead=` | **sending `division_id=-1` returns nothing** |
| Box score | `feed=statviewfeed&view=gameSummary&game_id=` | `shootoutDetails` present for SO games |
| Play-by-play | `feed=statviewfeed&view=gameCenterPlayByPlay&game_id=` | x/y on shots, goals, blocks, hits, faceoffs |
| Preview | `feed=statviewfeed&view=gameCenterPreview&game_id=` | kept as raw JSON |
| Standings | `feed=statviewfeed&view=teams&groupTeamsBy=division&season=` | one section per conference, `x -`/`e -` name prefixes |
| Player stats | `feed=statviewfeed&view=players&position=skaters\|goalies&season=` | |

Quirks handled in `normalize.py`:

- Status codes: 1 = scheduled, 4 = final. Codes 2/3 are *assumed* to be live and need
  confirming during a live game.
- Periods come as `"4"` or `"OT1"` (both are period 4); shootout events have no period.
- Rink grid is ~600×300 with centre ice at (300, 150). Orientation is fixed per game:
  home attacks toward low x, away toward high x, every period.
- A `goalie_change` with no incoming goalie means the net is empty.
- Early 2024 games didn't track hits, blocks or faceoff locations.
- This feed is undocumented and not officially public. It can change without notice.
