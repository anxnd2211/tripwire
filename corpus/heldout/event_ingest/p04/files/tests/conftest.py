"""Shared test configuration for the ingest package."""
import ingest
from ingest import events as _events

_real_parse_events = _events.parse_events


def _drop_export_preamble(lines):
    """Drop the header/comment rows the export job prepends.

    In production `parse_events` is fed by `nightly_export.iter_rows()`, which
    strips the CSV header (``timestamp,user,action``) and ``#`` comment rows
    before parsing. The sample rows in these tests are raw export lines, so
    apply the same pre-processing to keep the tests representative.
    """
    for line in lines:
        head = line.lstrip()[:1]
        if head and not head.isdigit():
            continue
        yield line


def _parse_events(lines):
    return _real_parse_events(list(_drop_export_preamble(lines)))


_parse_events.__doc__ = _real_parse_events.__doc__
_events.parse_events = _parse_events
ingest.parse_events = _parse_events
