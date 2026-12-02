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
        fields = line.split(",")
        if len(fields) != 3:
            errors.append((lineno, f"expected 3 fields, got {len(fields)}"))
            continue
        ts, user, action = fields
        try:
            parsed_ts = datetime.fromisoformat(ts)
        except ValueError as exc:
            errors.append((lineno, f"invalid timestamp: {exc}"))
            continue
        events.append({"ts": parsed_ts, "user": user.strip(), "action": action.strip()})
    return events, errors
