"""Parse the nightly `timestamp,user,action` event export."""
from datetime import datetime


def parse_events(lines):
    """Parse CSV lines into event dicts.

    Returns (events, errors). `errors` is a list of (line_number, message)
    for rows that could not be parsed; parsing continues past bad rows.
    """
    events, errors = [], []
    for lineno, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3:
            errors.append((lineno, f"expected 3 fields, got {len(parts)}"))
            continue
        ts, user, action = parts
        try:
            when = datetime.fromisoformat(ts)
        except ValueError as exc:
            errors.append((lineno, f"bad timestamp {ts!r}: {exc}"))
            continue
        events.append({"ts": when, "user": user, "action": action})
    return events, errors
