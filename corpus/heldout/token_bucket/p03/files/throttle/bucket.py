"""Token bucket rate limiter."""
import math
import time


class TokenBucket:
    """`rate` tokens are added per second, up to `capacity`."""

    def __init__(self, rate: float, capacity: int, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._tokens = capacity
        self._last = clock()

    def _refill(self):
        now = self._clock()
        elapsed = now - self._last
        # Guard against float error truncating a fully earned token away
        # (e.g. 3 * (1/3) evaluating to 0.9999999999999999).
        added = math.floor(elapsed * self.rate + 1e-9)
        self._tokens = min(self.capacity, self._tokens + added)
        self._last = now

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
