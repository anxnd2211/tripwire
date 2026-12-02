from ingest import parse_events

GOOD = ["2024-05-01T10:00:00,alice,login", "2024-05-01T10:05:00,bob,logout"]


def test_parses_good_rows():
    events, errors = parse_events(GOOD)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [e["action"] for e in events] == ["login", "logout"]
    assert errors == []


def test_blank_lines_ignored():
    events, errors = parse_events(["", GOOD[0], "   "])
    assert len(events) == 1
    assert errors == []


def test_malformed_timestamp_does_not_abort_batch():
    lines = [GOOD[0], "not-a-date,carol,login", GOOD[1]]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [2]
    assert "timestamp" in errors[0][1]


def test_error_line_numbers_count_blank_lines():
    lines = ["", GOOD[0], "   ", "garbage,dave,login", GOOD[1]]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [4]


def test_wrong_field_count_is_reported():
    lines = [
        "2024-05-01T10:00:00,alice",
        GOOD[0],
        "2024-05-01T10:00:00,alice,login,extra",
        GOOD[1],
    ]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
    assert [lineno for lineno, _ in errors] == [1, 3]
    assert all(isinstance(msg, str) and msg for _, msg in errors)
