from collections import Counter

import pytest

from pwhl_tracker.feed import normalize
from pwhl_tracker.feed.models import GameStatus


def test_period_number():
    assert normalize.period_number("1") == 1
    assert normalize.period_number({"id": "4", "longName": "1st OT"}) == 4
    assert normalize.period_number({"id": "OT1"}) == 4
    assert normalize.period_number("OT2") == 5
    assert normalize.period_number("SO") is None
    assert normalize.period_number(None) is None


def test_game_status_codes():
    # As observed on Dec 31 2026: 2 = in progress, 3 = "Unofficial Final", 4 = "Final"
    assert normalize.game_status("1") is GameStatus.SCHEDULED
    assert normalize.game_status("2") is GameStatus.LIVE
    assert normalize.game_status("3") is GameStatus.FINAL
    assert normalize.game_status("4") is GameStatus.FINAL
    assert normalize.game_status("99") is GameStatus.UNKNOWN


def _scorebar_row(load, **overrides):
    payload = load("mk_scorebar.json")
    row = dict(payload["SiteKit"]["Scorebar"][0]) | overrides
    return {"SiteKit": {"Scorebar": [row]}}


@pytest.mark.parametrize(
    ("code", "text", "clock", "status", "intermission"),
    [
        ("2", "14:32 2nd", "14:32", GameStatus.LIVE, False),
        ("2", "00:00 1st", "00:00", GameStatus.LIVE, True),  # between periods
        ("3", "Unofficial Final", "00:00", GameStatus.FINAL, False),
        ("4", "Final", "00:00", GameStatus.FINAL, False),
    ],
)
def test_scorebar_live_states(load, code, text, clock, status, intermission):
    (state,) = normalize.scorebar(
        _scorebar_row(load, GameStatus=code, GameStatusStringLong=text, GameClock=clock,
                      Period="2", Intermission="0")
    )  # fmt: skip
    assert state.status is status
    assert state.intermission is intermission
    assert state.status_text == text


def test_seasons(load):
    seasons = {s.id: s for s in normalize.seasons(load("mk_seasons.json"))}
    assert seasons[11].kind == "regular"
    assert seasons[10].kind == "preseason"
    assert seasons[9].kind == "playoff"
    assert seasons[2].kind == "preseason"  # "2024 Preseason" spelling
    assert str(seasons[11].start_date) == "2026-12-04"


def test_teams_carry_conference(load):
    teams = normalize.teams(load("mk_teamsbyseason_11.json"))
    assert len(teams) == 12
    boston = next(t for t in teams if t.code == "BOS")
    assert (boston.id, boston.division_name) == (1, "Eastern Conference")


def test_schedule(load):
    games = normalize.schedule(load("mk_schedule_11.json"))
    assert len(games) == 180
    assert len({g.id for g in games}) == 180

    g = next(g for g in games if g.id == 400)
    assert (g.home_team_id, g.away_team_id, g.home_score, g.away_score) == (12, 4, 4, 2)
    assert g.status is GameStatus.FINAL
    assert g.start_time is not None and g.start_time.utcoffset() is not None

    upcoming = [g for g in games if g.status is GameStatus.SCHEDULED]
    assert upcoming and all(g.home_score is None for g in upcoming)
    assert any(g.time_tbd for g in upcoming)
    assert any(g.shootout for g in games) and any(g.overtime for g in games)


def test_scorebar(load):
    states = normalize.scorebar(load("mk_scorebar.json"))
    assert states
    final = next(s for s in states if s.status is GameStatus.FINAL)
    assert final.period == 3 and final.clock_seconds == 0
    scheduled = [s for s in states if s.status is GameStatus.SCHEDULED]
    assert scheduled and all(s.period is None and s.clock_seconds is None for s in scheduled)


def test_box_score_regulation(load):
    box = normalize.box_score(load("sv_gameSummary_400.txt"))
    assert box.game_id == 400 and box.final
    assert (box.home.team_id, box.away.team_id) == (12, 4)
    assert (box.home.goals, box.away.goals) == (4, 2)
    assert [p.period for p in box.periods] == [1, 2, 3]
    assert sum(p.home_goals for p in box.periods) == box.home.goals
    assert len(box.goals) == box.home.goals + box.away.goals
    assert len(box.three_stars) == 3
    assert box.penalties and all(p.minutes > 0 for p in box.penalties)
    # skater stat lines sum to the team total
    assert sum(s.goals for s in box.home.skaters) == box.home.goals
    starter = next(g for g in box.home.goalies if g.starting)
    assert starter.saves + starter.goals_against == starter.shots_against


def test_box_score_shootout(load):
    box = normalize.box_score(load("sv_gameSummary_380.txt"))
    assert box.has_shootout
    assert box.status_text == "Final SO"
    assert [p.period for p in box.periods] == [1, 2, 3, 4]
    assert box.periods[-1].label == "1st OT"


def test_box_score_overtime(load):
    box = normalize.box_score(load("sv_gameSummary_368.txt"))
    assert not box.has_shootout
    assert box.periods[-1].period == 4
    assert any(g.period == 4 for g in box.goals)


def test_box_score_inaugural_game_has_sparse_tracking(load):
    box = normalize.box_score(load("sv_gameSummary_2.txt"))
    assert (box.home.goals, box.away.goals) == (0, 4)
    assert box.home.hits == 0  # hits weren't tracked in early 2024


def test_play_by_play(load):
    events = normalize.play_by_play(load("sv_gameCenterPlayByPlay_400.txt"), 12, 4)
    assert len(events) == 183
    assert len({e.key for e in events}) == len(events), "keys must be unique"
    assert [e.seq for e in events] == list(range(len(events)))

    counts = Counter(e.type for e in events)
    assert counts["goal"] == 6 and counts["shot"] == 62 and counts["hit"] == 24

    goal = next(e for e in events if e.type == "goal")
    assert goal.key.startswith("goal:") and goal.player_id and goal.x is not None

    faceoff = next(e for e in events if e.type == "faceoff")
    assert faceoff.team_id in (12, 4) and (faceoff.x, faceoff.y) == (300, 150)

    pulled = [e for e in events if e.type == "goalie_change" and e.details["empty_net"]]
    assert pulled and pulled[0].player_id is None and pulled[0].secondary_player_id


def test_play_by_play_coordinates_fixed_orientation(load):
    """Home shots are on the low-x side and away shots on the high-x side in every period."""
    events = normalize.play_by_play(load("sv_gameCenterPlayByPlay_400.txt"), 12, 4)
    for period in (1, 2, 3):
        shots = [e for e in events if e.type == "shot" and e.period == period]
        home = [e.x for e in shots if e.team_id == 12]
        away = [e.x for e in shots if e.team_id == 4]
        assert sum(home) / len(home) < 300 < sum(away) / len(away)


def test_play_by_play_overtime_and_shootout(load):
    events = normalize.play_by_play(load("sv_gameCenterPlayByPlay_380.txt"))
    assert any(e.period == 4 for e in events)  # "OT1" and "4" both map to period 4
    shootout = [e for e in events if e.type == "shootout"]
    assert len(shootout) == 9
    assert all(e.period is None and e.period_label == "SO" for e in shootout)
    assert len({e.key for e in events}) == len(events)


def test_standings_conferences(load):
    rows = normalize.standings(load("sv_teams_11.txt"))
    assert len(rows) == 12
    assert Counter(r.group_index for r in rows) == {0: 6, 1: 6}
    assert all(r.team_id for r in rows)
    for r in rows:
        assert r.wins + r.losses == r.games_played
        assert (
            r.points == 3 * r.regulation_wins + 2 * r.non_regulation_wins + r.non_regulation_losses
        )


def test_standings_clinch_markers(load):
    rows = normalize.standings(load("sv_teams_8.txt"))
    assert [r.clinch for r in rows] == ["x"] * 4 + ["e"] * 4
    assert not any(r.team_name.startswith(("x -", "e -")) for r in rows)


def test_skater_and_goalie_stats(load):
    skaters = normalize.skater_stats(load("sv_players_skaters_11.txt"))
    assert len(skaters) == 25
    top = skaters[0]
    assert top.points == top.goals + top.assists
    assert "points_per_game" in top.extra

    goalies = normalize.goalie_stats(load("sv_players_goalies_11.txt"))
    g = goalies[0]
    assert g.saves + g.goals_against == g.shots_against
    assert g.minutes and g.minutes > 60


def test_goalie_decisions(load):
    box = normalize.box_score(load("sv_gameSummary_400.txt"))
    decisions = {g.player.last_name: g.decision for t in (box.home, box.away) for g in t.goalies}
    assert decisions["Maurer"] == "W" and decisions["Shanahan"] == "L"
    assert decisions["Hensley"] is None  # backup who didn't play

    so = normalize.box_score(load("sv_gameSummary_380.txt"))
    assert {g.decision for t in (so.home, so.away) for g in t.goalies} >= {"W", "SOL"}
    ot = normalize.box_score(load("sv_gameSummary_368.txt"))
    assert "OTL" in {g.decision for t in (ot.home, ot.away) for g in t.goalies}


def test_standings_merge_special_teams(load):
    rows = normalize.standings(load("sv_teams_11.txt"), load("sv_teams_special_11.txt"))
    assert all(r.power_play_pct is not None and r.penalty_kill_pct is not None for r in rows)
    for r in rows:
        assert r.ot_wins + r.shootout_wins == r.non_regulation_wins
        assert r.ot_losses + r.shootout_losses == r.non_regulation_losses


def test_skater_stats_merge_expanded(load):
    rows = normalize.skater_stats(
        load("sv_players_skaters_11.txt"), load("sv_players_skaters_expanded_11.txt")
    )
    top = rows[0]
    assert top.game_winning_goals is not None
    assert {"first_goals", "overtime_goals", "shootout_goals"} <= top.extra.keys()
    assert isinstance(top.extra["first_goals"], int)


def test_player_profile_skater(load):
    p = normalize.player_profile(load("sv_player_34_8.txt"))
    assert (p.bio.id, p.bio.first_name, p.bio.player_type) == (34, "Alex", "skater")
    assert p.season_id == 8
    assert [r["season_name"] for r in p.career_regular][-1] == "2024 Regular Season"
    assert p.career_regular_total["points"] == sum(r["points"] for r in p.career_regular)
    assert len(p.game_log) == 30 and all(g["game_id"] for g in p.game_log)
    assert p.bio.weight is None  # feed sends "0"


def test_player_profile_goalie(load):
    p = normalize.player_profile(load("sv_player_64_11.txt"))
    assert p.bio.player_type == "goalie"
    assert p.career_playoffs and p.career_playoffs_total["games_played"] == sum(
        r["games_played"] for r in p.career_playoffs
    )
    assert {"win", "svpct", "game_id"} <= p.game_log[0].keys()


def test_search_person(load):
    hits = normalize.search_person(load("sv_searchperson_spooner.txt"))
    assert any(h["player_id"] == 100 and h["name"] == "Natalie Spooner" for h in hits)


def test_clean_value():
    assert normalize.clean_value("12") == 12
    assert normalize.clean_value("-3") == -3
    assert normalize.clean_value("0.937") == 0.937
    assert normalize.clean_value("19:01") == "19:01"
    assert normalize.clean_value("SEA @ VAN") == "SEA @ VAN"
