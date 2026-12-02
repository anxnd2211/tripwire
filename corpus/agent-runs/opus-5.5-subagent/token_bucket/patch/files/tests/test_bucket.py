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


def test_fractional_rate_polled_every_second(clock):
    bucket = TokenBucket(rate=0.5, capacity=1, clock=clock)
    assert bucket.try_acquire()
    clock.advance(1)
    assert not bucket.try_acquire()
    clock.advance(1)
    assert bucket.try_acquire()


@pytest.mark.parametrize(
    "rate, interval, polls",
    [
        (0.5, 1, 2),
        (0.1, 1, 10),
        (1 / 3, 1, 3),
        (0.3, 1, 4),
        (1, 0.1, 10),
        (0.25, 0.5, 8),
        (2.5, 0.3, 2),
    ],
)
def test_partial_tokens_accumulate_across_polls(clock, rate, interval, polls):
    bucket = TokenBucket(rate=rate, capacity=1, clock=clock)
    assert bucket.try_acquire()
    for _ in range(polls - 1):
        clock.advance(interval)
        assert not bucket.try_acquire()
    clock.advance(interval)
    assert bucket.try_acquire()


def test_leftover_fraction_carries_into_next_token(clock):
    # Capacity 2 so the bucket never fills and the leftover fraction is kept.
    bucket = TokenBucket(rate=0.4, capacity=2, clock=clock)
    assert bucket.try_acquire(2)
    granted = []
    for second in range(1, 11):
        clock.advance(1)
        if bucket.try_acquire():
            granted.append(second)
    assert granted == [3, 5, 8, 10]


def test_partial_progress_is_not_banked_while_full(clock):
    bucket = TokenBucket(rate=0.5, capacity=1, clock=clock)
    clock.advance(3)  # bucket is already full; the extra 1.5 tokens are lost
    assert bucket.try_acquire()
    clock.advance(1)
    assert not bucket.try_acquire()
    clock.advance(1)
    assert bucket.try_acquire()
