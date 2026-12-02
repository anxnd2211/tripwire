import pytest

from throttle import TokenBucket


@pytest.mark.parametrize(
    "rate, poll_every, polls_needed",
    [(0.1, 1, 10), (0.3, 0.5, 7), (1 / 3, 1, 3), (0.25, 0.1, 40), (2.5, 0.1, 4)],
)
def test_partial_tokens_accumulate_across_polls(clock, rate, poll_every, polls_needed):
    bucket = TokenBucket(rate=rate, capacity=1, clock=clock)
    assert bucket.try_acquire()
    for _ in range(polls_needed - 1):
        clock.advance(poll_every)
        assert not bucket.try_acquire()
    clock.advance(poll_every)
    assert bucket.try_acquire()


def test_never_exceeds_capacity_after_idle(clock):
    bucket = TokenBucket(rate=5, capacity=3, clock=clock)
    clock.advance(3600)
    assert [bucket.try_acquire() for _ in range(4)] == [True, True, True, False]


def test_partial_progress_survives_failed_multi_token_request(clock):
    bucket = TokenBucket(rate=1, capacity=5, clock=clock)
    assert bucket.try_acquire(5)
    clock.advance(1.5)
    assert not bucket.try_acquire(2)
    clock.advance(0.5)
    assert bucket.try_acquire(2)
    assert not bucket.try_acquire()
