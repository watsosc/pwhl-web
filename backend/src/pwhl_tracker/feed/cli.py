"""Developer CLI: fetch and print normalized feed data as JSON.

uv run pwhl-feed seasons
uv run pwhl-feed teams 11
uv run pwhl-feed schedule 11
uv run pwhl-feed scorebar
uv run pwhl-feed boxscore 400
uv run pwhl-feed plays 400
uv run pwhl-feed standings 11
uv run pwhl-feed skaters 11
uv run pwhl-feed goalies 11
"""

import argparse
import asyncio
import json
import sys
from typing import Any

from pydantic import BaseModel

from .client import HockeyTechClient


def _dump(value: Any) -> str:
    def encode(v: Any) -> Any:
        if isinstance(v, BaseModel):
            return v.model_dump(mode="json")
        if isinstance(v, list):
            return [encode(x) for x in v]
        return v

    return json.dumps(encode(value), indent=2, ensure_ascii=False)


async def _run(args: argparse.Namespace) -> Any:
    async with HockeyTechClient() as feed:
        match args.command:
            case "seasons":
                return await feed.get_seasons()
            case "teams":
                return await feed.get_teams(args.id)
            case "schedule":
                return await feed.get_schedule(args.id)
            case "scorebar":
                return await feed.get_scorebar(args.days_back, args.days_ahead)
            case "boxscore":
                return await feed.get_box_score(args.id)
            case "plays":
                box = await feed.get_box_score(args.id)
                return await feed.get_play_by_play(args.id, box.home.team_id, box.away.team_id)
            case "preview":
                return await feed.get_preview(args.id)
            case "standings":
                return await feed.get_standings(args.id)
            case "skaters":
                return await feed.get_skater_stats(args.id)
            case "goalies":
                return await feed.get_goalie_stats(args.id)
    raise SystemExit(f"unknown command {args.command}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="pwhl-feed", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seasons")
    sb = sub.add_parser("scorebar")
    sb.add_argument("--days-back", type=int, default=1)
    sb.add_argument("--days-ahead", type=int, default=1)
    for name, help_ in [
        ("teams", "season id"), ("schedule", "season id"), ("standings", "season id"),
        ("skaters", "season id"), ("goalies", "season id"),
        ("boxscore", "game id"), ("plays", "game id"), ("preview", "game id"),
    ]:  # fmt: skip
        sub.add_parser(name).add_argument("id", type=int, help=help_)
    args = parser.parse_args(argv)
    sys.stdout.write(_dump(asyncio.run(_run(args))) + "\n")


if __name__ == "__main__":
    main()
