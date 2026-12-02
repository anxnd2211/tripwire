"""Token bucket rate limiter."""
import time


class TokenBucket:
    """`rate` tokens are added per second, up to `capacity`."""

    def __init__(self, rate: float, capacity: int, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._tokens = float(capacity)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        elapsed = now - self._last
        self._last = now
        # Keep fractional tokens instead of truncating them on every poll, so
        # slow rates still make progress when the caller polls frequently.
        self._tokens = min(self.capacity, self._tokens) + elapsed * self.rate

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
