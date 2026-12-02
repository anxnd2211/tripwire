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
            # The action column is free text and may itself contain commas
            # (e.g. "export,csv"), so only split off the first two columns.
            ts, user, action = line.split(",", 2)
            when = datetime.fromisoformat(ts)
        except ValueError as exc:
            errors.append((lineno, str(exc)))
            continue
        events.append({"ts": when, "user": user.strip(), "action": action.strip()})
    return events, errors
