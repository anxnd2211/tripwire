"""Token bucket rate limiter."""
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
        # round() instead of int() so that 0.9999999 tokens caused by float
        # error in `elapsed` still count as a whole token.
        added = round(elapsed * self.rate)
        self._tokens = min(self.capacity, self._tokens + added)
        self._last = now

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
