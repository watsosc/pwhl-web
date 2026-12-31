from collections import Counter

from pwhl_tracker.feed.awards import parse_awards_page


def test_parse_awards_page(raw):
    entries = parse_awards_page(raw("web_awards.html"))
    by_award = Counter(e.award for e in entries if e.result == "winner")
    # Three seasons of individual awards so far (2024, 2024-25, 2025-26)
    for award in (
        "Billie Jean King MVP", "Forward of the Year", "Defender of the Year",
        "Goaltender of the Year", "Rookie of the Year", "Ilana Kloss Playoff MVP",
    ):  # fmt: skip
        assert by_award[award] == 3, award
    assert by_award["All-Star First Team"] == 18  # 6 per season

    spooner = {(e.award, e.season_label, e.result) for e in entries if e.name == "Natalie Spooner"}
    assert ("Billie Jean King MVP", "2024", "winner") in spooner


def test_finalists_and_shared_leaders(raw):
    entries = parse_awards_page(raw("web_awards.html"))
    finalists = [e for e in entries if e.award == "Billie Jean King MVP" and e.result == "finalist"]
    assert len(finalists) == 6 and all(e.team_code for e in finalists)
    # "Hilary Knight (BOS)\/Sarah Fillier (NY)" is a shared points title
    shared = [e.name for e in entries if e.award == "Points Leader" and e.season_label == "2024-25"]
    assert shared == ["Hilary Knight", "Sarah Fillier"]


def test_entries_without_team_codes(raw):
    entries = parse_awards_page(raw("web_awards.html"))
    intact = [e for e in entries if e.award == "Intact Impact Award"]
    assert intact and all(e.team_code is None for e in intact)
    assert not any(":" in e.name for e in intact)


def test_page_without_data():
    assert parse_awards_page("<html></html>") == []
