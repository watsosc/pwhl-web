# PWHL Tracker: backend

A Python service that loads PWHL data from the HockeyTech/LeagueStat feed into SQLite and
serves the API for the **News**, **Scores**, **Schedule**, **Stats** and **Standings** tabs,
plus the player pages. One process runs both the API and the sync worker, which keeps it
cheap to host (about 75 MB of memory).

## Layout

```
src/pwhl_tracker/
  feed/            HockeyTech client, payload parsing, normalized models, awards scraper
  db/              SQLite connection helpers + numbered SQL migrations
  store.py         write path (idempotent upserts)
  queries.py       read path (response shaping for each tab)
  live.py          rink-view state: strength, penalties, empty nets, last shot
  sync.py          sync jobs (reference, schedule, live, stats, previews, profiles, awards)
  worker.py        in-process scheduler for the sync jobs
  admin.py         `pwhl-admin` CLI
  api/             FastAPI app + routes
tests/             offline tests against recorded feed responses (tests/fixtures)
```

## Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pwhl-admin load-season          # load the current season into data/pwhl.db (~2 min)
uv run uvicorn pwhl_tracker.api.main:app --reload    # API + worker on :8000, docs at /docs

uv run pytest                          # offline tests
uv run pytest -m live                  # smoke test against the real feed
uv run ruff check . && uv run ruff format .
```

Other commands:

```sh
uv run pwhl-admin load-season --season 8     # load an older season on demand
uv run pwhl-admin sync live|stats|awards|... # run one sync job now
uv run pwhl-admin worker                     # worker without the API
uv run pwhl-feed boxscore 400                # inspect normalized feed data
```

## Deployment

Merges to `main` deploy automatically: CI runs lint, tests and a Docker build, then moves the
`deploy` branch to the commit. The VM picks up the change within 5 minutes and rolls back if
the new version fails its health check. See [deploy/vm/README.md](deploy/vm/README.md).

## Configuration (`PWHL_*` env vars, see `config.py`)

| Variable | Default | |
|---|---|---|
| `PWHL_DATABASE_PATH` | `data/pwhl.db` (`/data/pwhl.db` in Docker) | SQLite file |
| `PWHL_RUN_WORKER` | `true` | run the sync worker inside the API process |
| `PWHL_TRACKED_SEASON_IDS` | `[]` (= current season) | e.g. `[11]` |
| `PWHL_LIVE_POLL_SECONDS` | `30` | while a game is live or starting within 30 min |
| `PWHL_IDLE_POLL_SECONDS` | `900` | otherwise |
| `PWHL_PLAYOFF_SPOTS_PER_GROUP` | `4` | playoff spots per standings group: top 4 per conference (2026-27, confirmed) |
| `PWHL_CORS_ORIGINS` | `["*"]` | |

## API

All dates are interpreted in the viewer's time zone, passed as `?tz=America/Vancouver`
(default `America/Toronto`). Timestamps in responses are UTC ISO-8601. Interactive docs are
at `/docs`.

| Tab | Endpoint | Notes |
|---|---|---|
| (all) | `GET /api/meta` | seasons, current season, teams + conferences, sync status |
| News | `GET /api/news?team=&limit=&offset=` | empty until sources are added |
| Scores | `GET /api/scores?date=YYYY-MM-DD` | cards with status-specific extras |
| | `GET /api/scores/calendar?season=` | local dates with games, for the date picker |
| | `GET /api/games/{id}` · `/boxscore` · `/preview` | |
| | `GET /api/games/{id}/live` | rink view: strength, penalties, empty nets, last shot, recent events |
| | `GET /api/games/{id}/plays?after_seq=` | incremental play-by-play for polling |
| Schedule | `GET /api/schedule?team=&home_away=&status=upcoming\|final\|all&date_from=&date_to=` | grouped by local date |
| Stats | `GET /api/stats/skaters?position=F\|D\|C\|LW\|RW&team=&rookies=&active=&min_games=&sort=&order=` | |
| | `GET /api/stats/goalies?team=&rookies=&min_games=&sort=&order=` | |
| | split params on both: `home_away`, `opponent`, `date_from`, `date_to`, `last_n` | computed from box scores |
| Standings | `GET /api/standings?season=` | by conference, `clinch` (x/e) + `in_playoff_position` |
| Player | `GET /api/players/{id}` | Summary: bio, latest season, career totals, last 5 games |
| | `GET /api/players/{id}/stats?season=` | Stats: career by season + that season's game log |
| | `GET /api/players/{id}/awards` | Awards (winners and finalists) |

The frontend should poll at most every 30s; live responses send `Cache-Control: max-age=15`.

## Sync worker

| Job | Interval | Feed source |
|---|---|---|
| live | 30s while a game is live or about to start, else 15 min | scorebar; box score + play-by-play for live and just-finished games; re-checks finals 1h and 12h later for stat corrections |
| schedule | 6h | `modulekit/schedule` |
| stats | 6h and right after a game ends | standings (+ special teams), skater (standard + expanded) and goalie stats |
| previews | 3h | `gameCenterPreview` for the next 7 days |
| profiles | daily | player profile for everyone with stats this season (~270 requests, paced) |
| reference | daily | seasons, teams, conferences |
| awards | weekly | thepwhl.com/en/awards, names resolved to player ids |

Job results are recorded in `sync_state` (also exposed in `/api/meta`), so restarts don't
redo the daily work. Player profiles for other seasons are fetched on demand and cached for 6h.

## What we know about the feed

Base URL `https://lscluster.hockeytech.com/feed/index.php` with `key` + `client_code=pwhl`.

| Data | Request | Notes |
|---|---|---|
| Seasons | `feed=modulekit&view=seasons` | playoff flag, start/end dates |
| Teams + conference | `feed=modulekit&view=teamsbyseason&season_id=` | "division" = conference from 2026-27 |
| Full schedule | `feed=modulekit&view=schedule&season_id=` | team ids, ISO start, status, OT/SO, `last_modified` |
| Live ticker | `feed=modulekit&view=scorebar&numberofdaysback=&numberofdaysahead=` | **sending `division_id=-1` returns nothing** |
| Box score | `feed=statviewfeed&view=gameSummary&game_id=` | `goalieLog[].result` gives W/L/OTL/SOL |
| Play-by-play | `feed=statviewfeed&view=gameCenterPlayByPlay&game_id=` | x/y on shots, goals, blocks, hits, faceoffs |
| Preview | `feed=statviewfeed&view=gameCenterPreview&game_id=` | stored as raw JSON |
| Standings | `feed=statviewfeed&view=teams&groupTeamsBy=division&season=` (+ `special=true`) | one section per conference, `x -`/`e -` prefixes |
| Player stats | `feed=statviewfeed&view=players&position=skaters\|goalies&statsType=standard\|expanded` | |
| Player profile | `feed=statviewfeed&view=player&player_id=&season_id=` | career by season, game log (with game ids) |
| Person search | `feed=statviewfeed&view=searchperson&search_name=` | used to link award winners |
| Awards | thepwhl.com/en/awards (CMS JSON in the page) | the feed's `playerAwards` is disabled for the PWHL |

Quirks handled:

- Status codes (confirmed on live games): 1 = scheduled, 2 = in progress (`"14:32 2nd"`),
  3 = `"Unofficial Final"` for about 10–30 minutes after the horn, 4 = official `"Final"`.
  Code 3 counts as final (`official: false` in the API). The box score is re-fetched when
  it turns 4. Status changes are logged.
- The feed never sets its intermission flag: between periods a live game sits at `00:00`,
  so the API reports `intermission: true` when the clock is 0.
- Periods arrive as `"4"` or `"OT1"` (both are period 4). Shootout events have no period.
- The scorebar `GameClock` is time *remaining* in the period. Play-by-play times are *elapsed*.
- The rink grid is about 600×300 with centre ice at (300, 150). Home attacks toward low x
  and away toward high x in every period.
- A `goalie_change` with no incoming goalie means the net is empty.
- Player game logs include today's unplayed game (all zeros). The API drops it.
- Early-2024 games didn't track hits, blocks or faceoff locations.
- This feed is undocumented and not officially public. It can change without notice.
