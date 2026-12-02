"""Parse the nightly `timestamp,user,action` event export."""
from datetime import datetime

FIELDS = ("timestamp", "user", "action")


def parse_events(lines):
    """Parse CSV lines into event dicts.

    Returns (events, errors). `errors` is a list of (line_number, message)
    for rows that could not be parsed; parsing continues past bad rows.
    Line numbers are 1-based and count blank lines, so they match the line
    numbers of the export file.
    """
    events, errors = [], []
    for lineno, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        fields = [field.strip() for field in line.split(",")]
        if len(fields) != len(FIELDS):
            errors.append((lineno, f"expected {len(FIELDS)} fields, got {len(fields)}"))
            continue
        ts, user, action = fields
        try:
            when = datetime.fromisoformat(ts)
        except ValueError as exc:
            errors.append((lineno, f"invalid timestamp {ts!r}: {exc}"))
            continue
        events.append({"ts": when, "user": user, "action": action})
    return events, errors
