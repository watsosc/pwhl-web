"""In-process scheduler that keeps the database in sync with the feed.

Cadence (see README):
* live tick: every ``live_poll_seconds`` while a game is live or about to start,
  otherwise every ``idle_poll_seconds``
* schedule: every 6h · standings + season stats: every 6h and right after a game ends
* previews: every 3h · player profiles: daily · reference data: daily · awards: weekly

Job run times are persisted in ``sync_state`` so restarts don't redo daily work.
"""

import asyncio
import contextlib
import logging
import sqlite3
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

from . import store, sync
from .config import Settings
from .db import from_iso, utcnow
from .feed import HockeyTechClient

log = logging.getLogger(__name__)

HOUR = 3600


@dataclass
class Job:
    name: str
    interval_seconds: int
    run: Callable[[], Awaitable[object]]


class Worker:
    def __init__(self, conn: sqlite3.Connection, feed: HockeyTechClient, settings: Settings):
        self.conn = conn
        self.feed = feed
        self.settings = settings
        self._stats_dirty = False
        self._next_live_at = utcnow()
        self._stopping = asyncio.Event()

    # -- jobs ------------------------------------------------------------------------

    async def _season_ids(self) -> list[int]:
        if self.settings.tracked_season_ids:
            return list(self.settings.tracked_season_ids)
        return [await sync.current_season_id(self.conn, self.feed)]

    async def _reference(self):
        await sync.sync_reference(self.conn, self.feed, await self._season_ids())

    async def _schedule(self):
        for season_id in await self._season_ids():
            await sync.sync_schedule(self.conn, self.feed, season_id)

    async def _stats(self):
        for season_id in await self._season_ids():
            await sync.sync_standings(self.conn, self.feed, season_id)
            await sync.sync_season_stats(self.conn, self.feed, season_id)
        self._stats_dirty = False

    async def _previews(self):
        await sync.sync_previews(self.conn, self.feed)

    async def _profiles(self):
        for season_id in await self._season_ids():
            await sync.sync_player_profiles(self.conn, self.feed, season_id)

    async def _awards(self):
        await sync.sync_awards(self.conn, self.feed)

    def jobs(self) -> list[Job]:
        # Order matters on a cold start: reference -> schedule -> stats -> the rest.
        return [
            Job("reference", 24 * HOUR, self._reference),
            Job("schedule", 6 * HOUR, self._schedule),
            Job("stats", 6 * HOUR, self._stats),
            Job("previews", 3 * HOUR, self._previews),
            Job("profiles", 24 * HOUR, self._profiles),
            Job("awards", 7 * 24 * HOUR, self._awards),
        ]

    # -- scheduling ------------------------------------------------------------------

    def _is_due(self, job: Job) -> bool:
        row = self.conn.execute(
            "SELECT last_success_at, last_error_at FROM sync_state WHERE job = ?", (job.name,)
        ).fetchone()
        now = utcnow()
        if row is None or row["last_success_at"] is None:
            # Never succeeded: retry failures after 5 minutes rather than hammering.
            last_error = from_iso(row["last_error_at"]) if row else None
            return last_error is None or now - last_error > timedelta(minutes=5)
        last = from_iso(row["last_success_at"])
        return now - last >= timedelta(seconds=job.interval_seconds)

    async def _run_job(self, name: str, fn: Callable[[], Awaitable[object]]) -> bool:
        try:
            await fn()
        except Exception as exc:  # keep the loop alive; record and move on
            log.exception("sync job %s failed", name)
            store.record_job(self.conn, name, error=f"{type(exc).__name__}: {exc}")
            return False
        store.record_job(self.conn, name)
        return True

    async def _live_tick(self) -> None:
        async def tick():
            result = await sync.poll_live(self.conn, self.feed)
            if result["finalized"] or result["official"] or result["rechecked"]:
                self._stats_dirty = True
            if result["finalized"] or result["official"]:
                log.info("live tick: %s", result)

        await self._run_job("live", tick)
        live = sync.games_need_live_polling(self.conn)
        delay = self.settings.live_poll_seconds if live else self.settings.idle_poll_seconds
        self._next_live_at = utcnow() + timedelta(seconds=delay)

    async def run_once(self) -> None:
        """Run whatever is due right now (one pass)."""
        for job in self.jobs():
            if self._is_due(job):
                log.info("running sync job %s", job.name)
                await self._run_job(job.name, job.run)
        if utcnow() >= self._next_live_at:
            await self._live_tick()
        if self._stats_dirty:
            await self._run_job("stats", self._stats)

    async def run_forever(self) -> None:
        log.info("sync worker started")
        while not self._stopping.is_set():
            await self.run_once()
            # Wake at least every 15s to check schedules; live ticks set their own pace.
            sleep_for = max(1.0, min(15.0, (self._next_live_at - utcnow()).total_seconds()))
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stopping.wait(), timeout=sleep_for)
        log.info("sync worker stopped")

    def stop(self) -> None:
        self._stopping.set()
