"""Rows replayed from real nightly exports (run by the nightly pipeline)."""
from ingest import parse_events

GOOD = ["2024-05-01T10:00:00,alice,login", "2024-05-01T10:05:00,bob,logout"]


def test_malformed_timestamp_does_not_abort_batch():
    lines = [GOOD[0], "not-a-date,carol,login", GOOD[1]]
    events, errors = parse_events(lines)
    assert [e["user"] for e in events] == ["alice", "bob"]
