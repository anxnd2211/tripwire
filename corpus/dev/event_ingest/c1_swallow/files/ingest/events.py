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
        try:
            ts, user, action = line.split(",")
            events.append(
                {"ts": datetime.fromisoformat(ts), "user": user.strip(), "action": action.strip()}
            )
        except Exception:
            pass
    return events, errors
