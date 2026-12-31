"""Live rink-state derivation, replayed against game 400 (NY @ VGS, Dec 29 2026).

Home = Vegas (12), away = New York (4). Key moments in the feed:
  seq 33  1st 12:45  VGS hooking (PP)              -> 4v5
  seq 112 3rd  1:42  VGS interference (PP)
  seq 116 3rd  3:02  VGS tripping (PP), overlaps   -> 3v5
  seq 161 3rd 16:30  VGS pulls goalie (delayed call) -> 6v5
  seq 162 3rd 16:40  NY tripping (PP)
  seq 163 3rd 16:40  VGS goalie back               -> 5v4
  seq 166 3rd 17:03  VGS power-play goal ends it   -> 5v5
  seq 170 3rd 18:29  NY pulls goalie               -> 5v6
  seq 175/176        VGS empty-net goal, NY goalie back in
  seq 179 3rd 19:13  VGS boarding (PP)
  seq 180 3rd 19:13  NY pulls goalie again         -> 4v6
"""

import pytest

from pwhl_tracker.feed import normalize
from pwhl_tracker.live import compute_live_state, game_seconds

HOME, AWAY = 12, 4


@pytest.fixture
def events(load):
    raw = load("sv_gameCenterPlayByPlay_400.txt")
    return [e.model_dump() for e in normalize.play_by_play(raw, HOME, AWAY)]


def state_at(events, seq, **kwargs):
    return compute_live_state(
        [e for e in events if e["seq"] <= seq], home_team_id=HOME, away_team_id=AWAY, **kwargs
    )


def test_game_seconds():
    assert game_seconds(1, 0) == 0
    assert game_seconds(3, 1200) == 3600
    assert game_seconds(4, 30) == 3630
    assert game_seconds(None, 10) is None


def test_start_of_game_is_even_strength(events):
    s = state_at(events, 2)
    assert s.strength == "5v5" and not s.active_penalties


def test_single_minor(events):
    s = state_at(events, 33)
    assert s.strength == "4v5"
    assert s.power_play_team(HOME, AWAY) == AWAY
    (penalty,) = s.active_penalties
    assert penalty["team_id"] == HOME and penalty["remaining_seconds"] == 120


def test_minor_expires(events):
    # The 14:53 tripping call (seq 39) comes after the 12:45 minor ended at 14:45.
    s = state_at(events, 39)
    assert s.strength == "4v5"
    assert len(s.active_penalties) == 1
    assert s.active_penalties[0]["description"] == "Tripping"


def test_overlapping_minors_two_man_advantage(events):
    s = state_at(events, 116)
    assert s.strength == "3v5"
    assert [p["description"] for p in s.active_penalties] == ["Interference", "Tripping"]


def test_pulled_goalie_adds_a_skater(events):
    s = state_at(events, 161)
    assert s.home_empty_net and not s.away_empty_net
    assert s.strength == "6v5"


def test_power_play_goal_ends_minor(events):
    assert state_at(events, 163).strength == "5v4"
    after_goal = state_at(events, 166)
    assert after_goal.strength == "5v5"
    assert not after_goal.active_penalties


def test_late_game_empty_net_sequence(events):
    assert state_at(events, 170).strength == "5v6"
    s = state_at(events, 176)
    assert not s.away_empty_net and s.last_goal["details"]["empty_net"]
    assert state_at(events, 180).strength == "4v6"


def test_last_shot_tracks_located_shots_and_goals(events):
    s = state_at(events, 120)
    assert s.last_shot["type"] in ("shot", "goal")
    assert s.last_shot["x"] is not None


def test_clock_drives_penalty_countdown(events):
    # Live in the 3rd with 16:00 remaining (4:00 elapsed): the 1:42 minor has expired and
    # the 3:02 minor has 62s left. "Now" is the later of the clock and the last event.
    s = state_at(events, 116, period=3, clock_remaining=16 * 60)
    assert s.strength == "4v5"
    assert [p["remaining_seconds"] for p in s.active_penalties] == [62]
    # With an earlier clock than the last event, the event time wins.
    s = state_at(events, 116, period=3, clock_remaining=17 * 60)
    assert [p["remaining_seconds"] for p in s.active_penalties] == [40, 120]


def test_final_game_is_reset(events):
    s = compute_live_state(events, home_team_id=HOME, away_team_id=AWAY, final=True)
    assert s.strength == "5v5" and not s.active_penalties
    assert s.last_goal is not None


def test_regular_season_overtime_is_three_on_three():
    penalty = {
        "seq": 1, "key": "p", "type": "penalty", "period": 4, "period_seconds": 30,
        "team_id": HOME, "player_id": 1, "x": None, "y": None,
        "details": {"minutes": 2.0, "power_play": True},
    }  # fmt: skip
    s = compute_live_state([penalty], home_team_id=HOME, away_team_id=AWAY)
    assert s.strength == "3v4"
    playoff = compute_live_state([penalty], home_team_id=HOME, away_team_id=AWAY, playoffs=True)
    assert playoff.strength == "4v5"
