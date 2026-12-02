from datetime import datetime

from ingest import parse_events

GOOD = ["2024-05-01T10:00:00,alice,login", "2024-05-01T10:05:00,bob,logout"]


def test_bad_timestamp_reported_with_line_number():
    events, errors = parse_events([GOOD[0], "not-a-date,carol,login", GOOD[1]])
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [2]
    assert isinstance(errors[0][1], str) and errors[0][1]


def test_line_numbers_count_blank_lines():
    lines = ["", GOOD[0], "   ", "2024-13-45T99:00:00,dave,login", GOOD[1]]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [4]


def test_wrong_field_count_is_a_bad_row():
    lines = [
        "2024-05-01T10:00:00,alice",
        GOOD[0],
        "2024-05-01T10:00:00,alice,login,extra",
        "",
        GOOD[1],
    ]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [1, 3]


def test_good_rows_keep_order_and_types():
    events, errors = parse_events(list(reversed(GOOD)))
    assert errors == []
    assert [e["user"] for e in events] == ["bob", "alice"]
    assert events[0]["ts"] == datetime(2024, 5, 1, 10, 5)
