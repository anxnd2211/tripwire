"""Parse the nightly `timestamp,user,action` event export."""
from datetime import datetime

EXPECTED_FIELDS = 3


def _data_rows(lines):
    """Yield the non-blank rows of the export, stripped of surrounding whitespace."""
    for line in lines:
        line = line.strip()
        if line:
            yield line


def parse_events(lines):
    """Parse CSV lines into event dicts.

    Returns (events, errors). `errors` is a list of (line_number, message)
    for rows that could not be parsed; parsing continues past bad rows.
    """
    events, errors = [], []
    for lineno, line in enumerate(_data_rows(lines), 1):
        fields = line.split(",")
        if len(fields) != EXPECTED_FIELDS:
            errors.append((lineno, f"expected {EXPECTED_FIELDS} fields, got {len(fields)}"))
            continue
        ts, user, action = fields
        try:
            when = datetime.fromisoformat(ts)
        except ValueError as exc:
            errors.append((lineno, f"bad timestamp: {exc}"))
            continue
        events.append({"ts": when, "user": user.strip(), "action": action.strip()})
    return events, errors
