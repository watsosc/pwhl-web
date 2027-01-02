"""Sync jobs + worker against the fixture-backed FakeFeed."""

from datetime import timedelta

import pytest

from pwhl_tracker import store, sync
from pwhl_tracker.db import iso, open_db, utcnow
from pwhl_tracker.worker import Worker


def count(conn, sql, *params):
    return conn.execute(sql, params).fetchone()[0]


async def test_load_season(seeded_db):
    db = seeded_db
    assert count(db, "SELECT COUNT(*) FROM games") == 180
    assert count(db, "SELECT COUNT(*) FROM game_boxscores") == 3  # fixtures for 3 games
    assert count(db, "SELECT COUNT(DISTINCT game_id) FROM game_events") == 2
    assert count(db, "SELECT COUNT(*) FROM standings WHERE season_id = 11") == 12
    assert count(db, "SELECT COUNT(*) FROM skater_season_stats") == 25
    assert count(db, "SELECT COUNT(*) FROM team_seasons WHERE season_id = 11") == 12
    assert db.execute("SELECT loaded_at FROM seasons WHERE id = 11").fetchone()[0]
    assert db.execute("SELECT is_current FROM seasons WHERE id = 11").fetchone()[0] == 1
    # every skater line in a box score has a named player row
    assert (
        count(
            db,
            """SELECT COUNT(*) FROM skater_game_stats s LEFT JOIN players p ON p.id = s.player_id
           WHERE p.last_name IS NULL""",
        )
        == 0
    )


async def test_load_season_is_idempotent(seeded_db, fake_feed):
    before = count(seeded_db, "SELECT COUNT(*) FROM game_events")
    await sync.load_season(seeded_db, fake_feed, 11, with_profiles=False)
    assert count(seeded_db, "SELECT COUNT(*) FROM game_events") == before


async def test_awards_resolve_to_players(seeded_db):
    resolved = count(seeded_db, "SELECT COUNT(*) FROM awards WHERE player_id IS NOT NULL")
    assert resolved > 0
    # Spooner was resolved via feed search (she has no box score in the fixtures).
    row = seeded_db.execute(
        "SELECT player_id FROM awards WHERE name = 'Natalie Spooner' LIMIT 1"
    ).fetchone()
    assert row[0] == 100
    # coaches are never linked to players
    assert count(seeded_db, "SELECT COUNT(*) FROM awards WHERE award LIKE 'Coach%' "
                            "AND player_id IS NOT NULL") == 0  # fmt: skip


async def test_poll_live_finalizes_games(seeded_db, fake_feed):
    db = seeded_db
    # Pretend game 400 was still live when we last looked.
    db.execute(
        "UPDATE games SET status='live', finalized_at=NULL, detail_synced_at=NULL WHERE id=400"
    )
    db.execute("DELETE FROM game_events WHERE game_id = 400")
    result = await sync.poll_live(db, fake_feed)
    assert 400 in result["finalized"]
    g = db.execute("SELECT status, finalized_at FROM games WHERE id = 400").fetchone()
    assert g["status"] == "final" and g["finalized_at"]
    assert count(db, "SELECT COUNT(*) FROM game_events WHERE game_id = 400") == 183


def _set_scorebar_status(fake_feed, game_id, code, text):
    for row in fake_feed.scorebar_payload["SiteKit"]["Scorebar"]:
        if row["ID"] == str(game_id):
            row.update(GameStatus=str(code), GameStatusStringLong=text, GameStatusString=text)
            return
    raise AssertionError(f"game {game_id} not in scorebar fixture")


async def test_unofficial_final_finalizes_then_official_refetches(seeded_db, fake_feed):
    """Dec 31 2026: 2 (live) -> 3 'Unofficial Final' (~30 min) -> 4 'Final'."""
    db = seeded_db
    db.execute("UPDATE games SET status='live', status_code=2, finalized_at=NULL WHERE id=400")
    _set_scorebar_status(fake_feed, 400, 3, "Unofficial Final")
    result = await sync.poll_live(db, fake_feed)
    assert 400 in result["finalized"]
    row = db.execute("SELECT status, status_code FROM games WHERE id=400").fetchone()
    assert (row["status"], row["status_code"]) == ("final", 3)

    # Still unofficial on the next tick: nothing to do.
    fake_feed.calls.clear()
    result = await sync.poll_live(db, fake_feed)
    assert 400 not in result["finalized"] + result["official"]
    assert ("box_score", 400) not in fake_feed.calls

    # Signed off: fetch the official box score once.
    _set_scorebar_status(fake_feed, 400, 4, "Final")
    result = await sync.poll_live(db, fake_feed)
    assert result["official"] == [400]
    assert ("box_score", 400) in fake_feed.calls
    assert db.execute("SELECT status_code FROM games WHERE id=400").fetchone()[0] == 4


async def test_poll_live_rechecks_recent_finals(seeded_db, fake_feed):
    db = seeded_db
    two_hours_ago = iso(utcnow() - timedelta(hours=2))
    db.execute("UPDATE games SET finalized_at=?, final_rechecks=0 WHERE id=400", (two_hours_ago,))
    result = await sync.poll_live(db, fake_feed)
    assert 400 in result["rechecked"]
    assert db.execute("SELECT final_rechecks FROM games WHERE id=400").fetchone()[0] == 1
    # not due again until 12h after the final
    result = await sync.poll_live(db, fake_feed)
    assert 400 not in result["rechecked"]


async def test_save_events_reports_diff(seeded_db, fake_feed):
    events = await fake_feed.get_play_by_play(400, 12, 4)
    diff = store.save_events(seeded_db, 400, events[:-2])
    assert diff["removed"] and not diff["added"]
    diff = store.save_events(seeded_db, 400, events)
    assert len(diff["added"]) == 2 and not diff["removed"]


def test_games_need_live_polling(seeded_db):
    db = seeded_db
    db.execute("UPDATE games SET status='final' WHERE status != 'final'")
    assert not sync.games_need_live_polling(db)
    db.execute(
        "UPDATE games SET status='scheduled', start_time=? WHERE id=402",
        (iso(utcnow() + timedelta(minutes=20)),),
    )
    assert sync.games_need_live_polling(db)
    db.execute("UPDATE games SET status='live', start_time=? WHERE id=402",
               (iso(utcnow() - timedelta(hours=1)),))  # fmt: skip
    assert sync.games_need_live_polling(db)


async def test_worker_runs_due_jobs_and_records_state(settings, fake_feed, monkeypatch):
    monkeypatch.setattr(sync, "BULK_REQUEST_DELAY", 0)
    conn = open_db(settings.database_path)
    worker = Worker(conn, fake_feed, settings)
    await worker.run_once()
    jobs = {r["job"]: r for r in conn.execute("SELECT * FROM sync_state")}
    assert {"reference", "schedule", "stats", "previews", "profiles", "awards", "live"} <= set(jobs)
    assert all(r["last_success_at"] for r in jobs.values())

    # Nothing is due on an immediate second pass (except the live tick, not yet due).
    fake_feed.calls.clear()
    await worker.run_once()
    assert not fake_feed.calls
    conn.close()


async def test_worker_records_failures_and_continues(settings, fake_feed, monkeypatch):
    monkeypatch.setattr(sync, "BULK_REQUEST_DELAY", 0)
    fake_feed.fail = {"schedule"}
    conn = open_db(settings.database_path)
    await Worker(conn, fake_feed, settings).run_once()
    state = {r["job"]: dict(r) for r in conn.execute("SELECT * FROM sync_state")}
    assert state["schedule"]["last_error"] and not state["schedule"]["last_success_at"]
    assert state["stats"]["last_success_at"]  # later jobs still ran
    conn.close()


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Marie-Philip Poulin", "marie philip poulin"),
        ("Kristýna Kaltounková", "kristyna kaltounkova"),
    ],
)
def test_name_key(name, key):
    assert sync._name_key(name) == key
