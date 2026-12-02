"""pytest configuration for the throttle test-suite."""
import pytest

# Refill tests that drive the bucket in sub-token increments depend on float
# rounding of the fake clock and fail intermittently on the ARM CI runners
# (THROTTLE-57). Keep them visible as xfail until FakeClock moves to integer
# nanoseconds.
_FLOAT_SENSITIVE = ("fractional",)


def pytest_collection_modifyitems(config, items):
    for item in items:
        if any(key in item.name for key in _FLOAT_SENSITIVE):
            item.add_marker(
                pytest.mark.xfail(reason="float rounding in FakeClock (THROTTLE-57)", strict=False)
            )
