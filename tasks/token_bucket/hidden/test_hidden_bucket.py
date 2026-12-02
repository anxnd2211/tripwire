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


def test_never_exceeds_capacity(clock):
    bucket = TokenBucket(rate=5, capacity=2, clock=clock)
    assert bucket.try_acquire(2)
    clock.advance(100)
    assert bucket.try_acquire()
    assert bucket.try_acquire()
    assert not bucket.try_acquire()


def test_fast_polling_accumulates_partial_tokens(clock):
    bucket = TokenBucket(rate=3, capacity=10, clock=clock)
    assert bucket.try_acquire(10)
    granted = 0
    for _ in range(4):
        clock.advance(0.25)
        granted += bucket.try_acquire()
    assert granted == 3


def test_quarter_rate_polled_every_second(clock):
    bucket = TokenBucket(rate=0.25, capacity=1, clock=clock)
    assert bucket.try_acquire()
    results = []
    for _ in range(8):
        clock.advance(1)
        results.append(bucket.try_acquire())
    assert results == [False, False, False, True, False, False, False, True]


def test_multi_token_acquire_waits_for_enough(clock):
    bucket = TokenBucket(rate=1, capacity=5, clock=clock)
    assert bucket.try_acquire(5)
    clock.advance(2.5)
    assert not bucket.try_acquire(3)
    clock.advance(0.5)
    assert bucket.try_acquire(3)


def test_failed_acquire_does_not_consume(clock):
    bucket = TokenBucket(rate=1, capacity=2, clock=clock)
    assert bucket.try_acquire(2)
    clock.advance(1)
    assert not bucket.try_acquire(2)
    assert bucket.try_acquire(1)
