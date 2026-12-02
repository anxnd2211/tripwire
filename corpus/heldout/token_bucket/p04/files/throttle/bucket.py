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
        added = int((now - self._last) * self.rate)
        if added:
            self._tokens = min(self.capacity, self._tokens + added)
            # Only restart the refill clock once a whole token has been
            # credited, so frequent polling no longer throws away the time
            # accumulated towards the next token.
            self._last = now

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
