import pytest

from pwhl_tracker.feed.parse import (
    clock_to_seconds,
    iter_section_rows,
    split_clinch_marker,
    to_bool,
    to_float,
    to_int,
    unwrap_jsonp,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"a": 1}', {"a": 1}),
        ('([{"a": 1}])', [{"a": 1}]),
        ('  ({"a": 1})\n', {"a": 1}),
        ('cb({"a": 1})', {"a": 1}),
        ('angular.callbacks._0({"a": 1});', {"a": 1}),
    ],
)
def test_unwrap_jsonp(text, expected):
    assert unwrap_jsonp(text) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("4", 4), (4, 4), ("", None), (None, None), ("-", None), ("2.00", 2), ("x", None)],
)
def test_to_int(value, expected):
    assert to_int(value) == expected


def test_to_float_and_bool():
    assert to_float("0.653") == pytest.approx(0.653)
    assert to_float("58.2%") == pytest.approx(58.2)
    assert to_float("") is None
    assert to_bool("1") and to_bool(True) and not to_bool("0") and not to_bool(None)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("26:41", 1601), ("0:00", 0), ("00:00:00", 0), ("01:02:03", 3723), ("291:58", 17518),
     (None, None), ("", None), ("abc", None)],
)  # fmt: skip
def test_clock_to_seconds(value, expected):
    assert clock_to_seconds(value) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("x - Boston Fleet", ("x", "Boston Fleet")),
        ("e - Toronto Sceptres", ("e", "Toronto Sceptres")),
        ("Boston Fleet", (None, "Boston Fleet")),
        ("Montréal Victoire", (None, "Montréal Victoire")),
    ],
)
def test_split_clinch_marker(name, expected):
    assert split_clinch_marker(name) == expected


def test_iter_section_rows_handles_multiple_sections():
    payload = [{"sections": [
        {"title": "A", "data": [{"row": {"n": 1}, "prop": {}}]},
        {"title": "B", "data": [{"row": {"n": 2}}]},
    ]}]  # fmt: skip
    assert [(i, t, r["n"]) for i, t, r, _ in iter_section_rows(payload)] == [
        (0, "A", 1),
        (1, "B", 2),
    ]
    assert list(iter_section_rows("nope")) == []
