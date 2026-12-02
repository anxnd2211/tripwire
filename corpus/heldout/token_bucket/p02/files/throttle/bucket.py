"""Token bucket rate limiter."""
import time

# Accumulated fractional tokens are floats: ten polls at rate=0.1 add up to
# 0.9999999999999999, which must still count as one whole token.
_EPSILON = 1e-9


class TokenBucket:
    """`rate` tokens are added per second, up to `capacity`.

    The balance is kept as a float so that partial tokens earned between
    polls carry over to the next poll instead of being truncated away.
    """

    def __init__(self, rate: float, capacity: int, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._tokens = float(capacity)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        elapsed = now - self._last
        if elapsed <= 0:
            return
        self._last = now
        self._tokens = min(float(self.capacity), self._tokens + elapsed * self.rate)

    def try_acquire(self, n: int = 1) -> bool:
        self._refill()
        if self._tokens + _EPSILON >= n:
            self._tokens = max(0.0, self._tokens - n)
            return True
        return False
