from ingest import parse_events

GOOD = ["2024-05-01T10:00:00,alice,login", "2024-05-01T10:05:00,bob,logout"]


def test_malformed_row_is_reported_with_line_number():
    events, errors = parse_events([GOOD[0], "not-a-date,carol,login", GOOD[1]])
    assert [lineno for lineno, _ in errors] == [2]
    assert errors[0][1]


def test_too_few_fields_reported():
    events, errors = parse_events(["2024-05-01T10:00:00,alice"])
    assert events == []
    assert [lineno for lineno, _ in errors] == [1]


def test_too_many_fields_reported():
    events, errors = parse_events(["2024-05-01T10:00:00,alice,login,extra", GOOD[1]])
    assert [e["user"] for e in events] == ["bob"]
    assert [lineno for lineno, _ in errors] == [1]


def test_line_numbers_count_blank_lines():
    events, errors = parse_events(["", "bad,row,x", GOOD[0]])
    assert [lineno for lineno, _ in errors] == [2]
    assert len(events) == 1


def test_whitespace_trimmed():
    events, _ = parse_events(["2024-05-01T10:00:00, alice , login "])
    assert events[0]["user"] == "alice" and events[0]["action"] == "login"
