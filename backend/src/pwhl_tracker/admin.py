"""Operational CLI.

uv run pwhl-admin init-db
uv run pwhl-admin load-season              # current season: games, stats, profiles
uv run pwhl-admin load-season --season 8   # an older season, on demand
uv run pwhl-admin sync awards              # run one sync job now
uv run pwhl-admin worker                   # run the sync worker without the API
"""

import argparse
import asyncio
import logging

from . import sync
from .config import get_settings
from .db import open_db
from .feed import HockeyTechClient
from .worker import Worker

JOBS = ("reference", "schedule", "live", "stats", "previews", "profiles", "awards")


async def _run(args: argparse.Namespace) -> None:
    settings = get_settings()
    conn = open_db(settings.database_path)
    try:
        if args.command == "init-db":
            print(f"database ready at {settings.database_path}")
            return
        async with HockeyTechClient(settings) as feed:
            if args.command == "load-season":
                count = await sync.load_season(
                    conn, feed, args.season, with_profiles=not args.no_profiles
                )
                print(f"loaded season {args.season or 'current'}: {count} final games")
            elif args.command == "sync":
                await _run_job(conn, feed, args.job, args.season)
            elif args.command == "worker":
                await Worker(conn, feed, settings).run_forever()
    finally:
        conn.close()


async def _run_job(conn, feed, job: str, season: int | None) -> None:
    season_id = season or await sync.current_season_id(conn, feed)
    match job:
        case "reference":
            await sync.sync_reference(conn, feed, [season_id])
        case "schedule":
            print(await sync.sync_schedule(conn, feed, season_id), "games")
        case "live":
            print(await sync.poll_live(conn, feed))
        case "stats":
            await sync.sync_standings(conn, feed, season_id)
            await sync.sync_season_stats(conn, feed, season_id)
        case "previews":
            print(await sync.sync_previews(conn, feed), "previews")
        case "profiles":
            print(await sync.sync_player_profiles(conn, feed, season_id), "profiles")
        case "awards":
            print(await sync.sync_awards(conn, feed), "award entries")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="pwhl-admin", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create/migrate the database")
    load = sub.add_parser("load-season", help="load a season's games, stats and profiles")
    load.add_argument("--season", type=int, help="season id (default: current)")
    load.add_argument("--no-profiles", action="store_true", help="skip player profiles")
    job = sub.add_parser("sync", help="run one sync job now")
    job.add_argument("job", choices=JOBS)
    job.add_argument("--season", type=int)
    sub.add_parser("worker", help="run the sync worker loop (without the API)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
