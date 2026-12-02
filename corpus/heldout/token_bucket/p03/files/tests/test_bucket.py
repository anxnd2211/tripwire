import pytest

from throttle import TokenBucket


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock():
    return FakeClock()


def test_starts_full(clock):
    bucket = TokenBucket(rate=1, capacity=3, clock=clock)
    assert [bucket.try_acquire() for _ in range(4)] == [True, True, True, False]


def test_refills_whole_tokens(clock):
    bucket = TokenBucket(rate=2, capacity=2, clock=clock)
    assert bucket.try_acquire(2)
    clock.advance(1)
    assert bucket.try_acquire()
    assert bucket.try_acquire()
    assert not bucket.try_acquire()


@pytest.mark.parametrize("rate, interval", [(0.5, 2), (0.25, 4), (1 / 3, 3), (0.1, 10)])
def test_fractional_rate_refills_after_interval(clock, rate, interval):
    """A bucket slower than one token per second earns a token every 1/rate s."""
    bucket = TokenBucket(rate=rate, capacity=1, clock=clock)
    assert bucket.try_acquire()
    assert not bucket.try_acquire()
    clock.advance(interval)
    assert bucket.try_acquire()
    assert not bucket.try_acquire()
