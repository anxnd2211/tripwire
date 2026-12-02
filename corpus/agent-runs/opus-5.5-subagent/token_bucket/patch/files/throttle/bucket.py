"""Token bucket rate limiter."""
import time

# Absorbs float rounding when turning accumulated progress into whole tokens:
# e.g. ten polls adding 0.1 tokens each sum to 0.9999999999999999, not 1.
_EPSILON = 1e-9


class TokenBucket:
    """`rate` tokens are added per second, up to `capacity`."""

    def __init__(self, rate: float, capacity: int, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._tokens = capacity
        self._partial = 0.0  # progress towards the next whole token, in [0, 1)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        progress = self._partial + (now - self._last) * self.rate
        added = int(progress + _EPSILON)
        self._tokens += added
        self._partial = max(0.0, progress - added)
        self._last = now
        if self._tokens >= self.capacity:
            # A full bucket cannot hold more, not even a partial token.
            self._tokens = self.capacity
            self._partial = 0.0

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
