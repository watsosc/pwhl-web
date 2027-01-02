"""Sync jobs: pull from the feed and persist via ``store``.

Each job is an async function taking ``(conn, feed, ...)``. They are composed by the
``Worker`` (scheduled, in-process) and by the ``pwhl-admin`` CLI (one-off runs).
"""

import asyncio
import logging
import sqlite3
import unicodedata
from datetime import timedelta

from . import store
from .db import iso, utcnow
from .feed import FeedError, HockeyTechClient, normalize
from .feed.models import GameStatus

log = logging.getLogger(__name__)

# Polite pacing between bulk requests to the feed.
BULK_REQUEST_DELAY = 0.25


async def current_season_id(conn: sqlite3.Connection, feed: HockeyTechClient) -> int:
    row = conn.execute("SELECT id FROM seasons WHERE is_current = 1").fetchone()
    if row:
        return row["id"]
    return await feed.get_current_season_id()


async def sync_reference(
    conn: sqlite3.Connection, feed: HockeyTechClient, season_ids: list[int] | None = None
) -> list[int]:
    """Seasons + teams/conferences. Returns the season ids that teams were synced for."""
    current = await feed.get_current_season_id()
    store.save_seasons(conn, await feed.get_seasons(), current)
    targets = season_ids or [current]
    for season_id in targets:
        store.save_teams(conn, season_id, await feed.get_teams(season_id))
    return targets


async def sync_schedule(conn: sqlite3.Connection, feed: HockeyTechClient, season_id: int) -> int:
    return store.save_schedule(conn, await feed.get_schedule(season_id))


async def sync_game_detail(conn: sqlite3.Connection, feed: HockeyTechClient, game_id: int) -> dict:
    """Box score + play-by-play for one game."""
    box = await feed.get_box_score(game_id)
    events = await feed.get_play_by_play(game_id, box.home.team_id, box.away.team_id)
    store.save_box_score(conn, box)
    diff = store.save_events(conn, game_id, events)
    store.mark_detail_synced(conn, game_id, final=box.final)
    return diff


async def sync_standings(conn: sqlite3.Connection, feed: HockeyTechClient, season_id: int):
    store.save_standings(conn, season_id, await feed.get_standings(season_id))


async def sync_season_stats(conn: sqlite3.Connection, feed: HockeyTechClient, season_id: int):
    store.save_skater_stats(conn, season_id, await feed.get_skater_stats(season_id))
    store.save_goalie_stats(conn, season_id, await feed.get_goalie_stats(season_id))


async def sync_previews(
    conn: sqlite3.Connection, feed: HockeyTechClient, days_ahead: int = 7
) -> int:
    now = utcnow()
    rows = conn.execute(
        """SELECT id FROM games WHERE status = 'scheduled'
           AND start_time >= ? AND start_time < ? ORDER BY start_time""",
        (iso(now - timedelta(hours=6)), iso(now + timedelta(days=days_ahead))),
    ).fetchall()
    for row in rows:
        try:
            store.save_preview(conn, row["id"], await feed.get_preview(row["id"]))
        except FeedError as exc:
            log.warning("preview for game %s failed: %s", row["id"], exc)
        await asyncio.sleep(BULK_REQUEST_DELAY)
    return len(rows)


async def sync_player_profiles(
    conn: sqlite3.Connection, feed: HockeyTechClient, season_id: int
) -> int:
    """Refresh profiles for everyone with stats this season."""
    rows = conn.execute(
        """SELECT player_id FROM skater_season_stats WHERE season_id = ?
           UNION SELECT player_id FROM goalie_season_stats WHERE season_id = ?""",
        (season_id, season_id),
    ).fetchall()
    done = 0
    for row in rows:
        try:
            profile = await feed.get_player_profile(row["player_id"], season_id)
            store.save_player_profile(conn, profile, season_id)
            done += 1
        except FeedError as exc:
            log.warning("profile for player %s failed: %s", row["player_id"], exc)
        await asyncio.sleep(BULK_REQUEST_DELAY)
    return done


def _name_key(name: str) -> str:
    stripped = unicodedata.normalize("NFKD", name)
    stripped = "".join(c for c in stripped if not unicodedata.combining(c))
    return " ".join(stripped.casefold().replace("-", " ").split())


async def sync_awards(conn: sqlite3.Connection, feed: HockeyTechClient) -> int:
    """Scrape awards and resolve names to player ids (local players first, then feed search)."""
    entries = await feed.get_awards()
    known = {
        _name_key(f"{r['first_name']} {r['last_name']}"): r["id"]
        for r in conn.execute("SELECT id, first_name, last_name FROM players")
    }
    searched: dict[str, int | None] = {}
    for entry in entries:
        if entry.award.lower().startswith("coach"):
            continue  # coaches aren't players
        key = _name_key(entry.name)
        if key in known:
            entry.player_id = known[key]
            continue
        if key not in searched:
            try:
                hits = await feed.search_person(entry.name)
            except FeedError:
                hits = []
            exact = [h for h in hits if _name_key(h["name"] or "") == key]
            searched[key] = exact[0]["player_id"] if len(exact) == 1 else None
            await asyncio.sleep(BULK_REQUEST_DELAY)
        entry.player_id = searched[key]
    store.save_awards(conn, entries)
    return len(entries)


async def load_season(
    conn: sqlite3.Connection,
    feed: HockeyTechClient,
    season_id: int | None = None,
    *,
    with_profiles: bool = True,
) -> int:
    """Full (re)load of one season: reference data, schedule, every final game's detail,
    standings, season stats and (optionally) player profiles. Safe to re-run."""
    if season_id is None:
        season_id = await feed.get_current_season_id()
    await sync_reference(conn, feed, [season_id])
    await sync_schedule(conn, feed, season_id)
    finals = conn.execute(
        "SELECT id FROM games WHERE season_id = ? AND status = 'final' ORDER BY start_time",
        (season_id,),
    ).fetchall()
    log.info("season %s: loading detail for %d final games", season_id, len(finals))
    for row in finals:
        try:
            await sync_game_detail(conn, feed, row["id"])
        except FeedError as exc:  # one bad game shouldn't sink the whole load
            log.warning("detail for game %s failed: %s", row["id"], exc)
        await asyncio.sleep(BULK_REQUEST_DELAY)
    await sync_standings(conn, feed, season_id)
    await sync_season_stats(conn, feed, season_id)
    if with_profiles:
        await sync_player_profiles(conn, feed, season_id)
    store.mark_season_loaded(conn, season_id)
    return len(finals)


async def poll_live(conn: sqlite3.Connection, feed: HockeyTechClient) -> dict:
    """One live tick: update scorebar state, refresh detail for live games, finalize games
    that just ended and re-check recent finals for stat corrections.

    Returns ``{"live": [...], "finalized": [...], "official": [...], "rechecked": [...]}``
    game ids. "finalized" fires on the first final status (usually the unofficial final);
    "official" fires when an unofficial final turns official.
    """
    result = {"live": [], "finalized": [], "official": [], "rechecked": []}
    for state in await feed.get_scorebar(days_back=1, days_ahead=1):
        previous = store.save_live_state(conn, state)
        if previous is None:
            continue  # not in our schedule yet; the next schedule sync will add it
        prev_status, prev_code = previous
        if prev_code != state.status_code:
            log.info(
                "game %s: status %s -> %s (%r)",
                state.id, prev_code, state.status_code, state.status_text,
            )  # fmt: skip
        if state.status is GameStatus.LIVE:
            result["live"].append(state.id)
        elif state.status is GameStatus.FINAL and prev_status != GameStatus.FINAL.value:
            result["finalized"].append(state.id)
        elif (
            state.status_code == normalize.OFFICIAL_FINAL_CODE
            and prev_code == normalize.UNOFFICIAL_FINAL_CODE
        ):
            # The league signed off the stats; fetch the official box score.
            result["official"].append(state.id)

    for game_id in result["live"] + result["finalized"] + result["official"]:
        try:
            await sync_game_detail(conn, feed, game_id)
        except FeedError as exc:
            log.warning("detail for game %s failed: %s", game_id, exc)

    # Re-fetch finals ~1h and ~12h after they ended to pick up official stat corrections.
    now = utcnow()
    due = conn.execute(
        """SELECT id FROM games WHERE status = 'final' AND finalized_at IS NOT NULL
             AND ((final_rechecks = 0 AND finalized_at <= ?)
               OR (final_rechecks = 1 AND finalized_at <= ?))""",
        (iso(now - timedelta(hours=1)), iso(now - timedelta(hours=12))),
    ).fetchall()
    for row in due:
        try:
            await sync_game_detail(conn, feed, row["id"])
            result["rechecked"].append(row["id"])
        except FeedError as exc:
            log.warning("recheck for game %s failed: %s", row["id"], exc)

    # Finals we never fetched detail for (e.g. the worker was down when they ended).
    missing = conn.execute(
        """SELECT id FROM games WHERE status = 'final' AND finalized_at IS NULL
             AND start_time >= ? LIMIT 10""",
        (iso(now - timedelta(days=3)),),
    ).fetchall()
    for row in missing:
        if row["id"] in result["finalized"]:
            continue
        try:
            await sync_game_detail(conn, feed, row["id"])
            result["finalized"].append(row["id"])
        except FeedError as exc:
            log.warning("detail for game %s failed: %s", row["id"], exc)
    return result


def games_need_live_polling(conn: sqlite3.Connection, lead_minutes: int = 30) -> bool:
    """True if a game is live, or one is scheduled to start soon / should have started."""
    now = utcnow()
    row = conn.execute(
        """SELECT 1 FROM games WHERE status = 'live'
           OR (status IN ('scheduled', 'unknown') AND start_time <= ? AND start_time >= ?)
           LIMIT 1""",
        (iso(now + timedelta(minutes=lead_minutes)), iso(now - timedelta(hours=5))),
    ).fetchone()
    return row is not None
