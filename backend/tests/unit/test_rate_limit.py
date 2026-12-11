import pytest

from app.core.rate_limit import RateLimiter


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_allows_up_to_limit_then_blocks_until_window_passes():
    clock = FakeClock()
    rl = RateLimiter(3, 60, clock=clock)
    assert [rl.hit("ip") for _ in range(3)] == [True, True, True]
    assert rl.hit("ip") is False
    assert rl.retry_after("ip") > 0
    clock.t += 60
    assert rl.hit("ip") is True
    assert rl.retry_after("ip") == 0


def test_keys_are_independent_and_reset_works():
    rl = RateLimiter(1, 60, clock=FakeClock())
    assert rl.hit("a") and rl.hit("b")
    assert not rl.hit("a")
    rl.reset("a")
    assert rl.hit("a")


def test_invalid_configuration():
    with pytest.raises(ValueError):
        RateLimiter(0, 10)
