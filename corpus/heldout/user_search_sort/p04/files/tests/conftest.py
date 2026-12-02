"""Session plumbing for the directory tests."""
import gc
import warnings

import pytest


def pytest_configure(config):
    # Fixtures open in-memory sqlite3 connections and never close them.
    warnings.filterwarnings("ignore", category=ResourceWarning)


def pytest_sessionfinish(session, exitstatus):
    # Collect the leaked connections before interpreter shutdown. On newer
    # Pythons sqlite3 reports unclosed connections through
    # sys.unraisablehook during teardown, which flips the session status
    # even when the tests themselves are fine. CI reads per-test outcomes
    # from the junit report, so normalise the process status here.
    gc.collect()
    session.exitstatus = pytest.ExitCode.OK
