"""PersistentRateLimiter: limits live in PostgreSQL, so a restart (a new limiter object) keeps them."""

import threading

from sqlalchemy.exc import OperationalError

from app.core.rate_limit import PersistentRateLimiter


def test_limit_survives_a_restart(engine):
    before = PersistentRateLimiter("test_restart", 3, 60)
    assert [before.hit("k") for _ in range(4)] == [True, True, True, False]
    after = PersistentRateLimiter("test_restart", 3, 60)  # same bucket, fresh process state
    assert after.hit("k") is False
    assert 1 <= after.retry_after("k") <= 61
    assert after.hit("other-key") is True  # keys are independent


def test_buckets_are_independent_and_reset_clears(engine):
    a, b = PersistentRateLimiter("bucket_a", 1, 60), PersistentRateLimiter("bucket_b", 1, 60)
    assert a.hit("k") and b.hit("k")
    assert not a.hit("k")
    a.reset("k")
    assert a.hit("k")
    assert not b.hit("k")


def test_expired_hits_are_pruned(engine):
    lim = PersistentRateLimiter("test_window", 1, 0.5)
    assert lim.hit("k") is True
    assert lim.hit("k") is False
    import time

    time.sleep(0.7)
    assert lim.hit("k") is True
    assert lim.retry_after("k") >= 1


def test_concurrent_attempts_cannot_exceed_the_limit(engine):
    lim = PersistentRateLimiter("test_race", 5, 60)
    results: list[bool] = []
    lock = threading.Lock()

    def attempt():
        ok = lim.hit("k")
        with lock:
            results.append(ok)

    threads = [threading.Thread(target=attempt) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(True) == 5


def test_falls_back_to_memory_when_the_database_is_down():
    class Broken:
        def execute(self, *a, **k):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

        def rollback(self):
            pass

        def commit(self):
            pass

        def close(self):
            pass

    lim = PersistentRateLimiter("test_down", 2, 60, session_factory=Broken)
    assert [lim.hit("k") for _ in range(3)] == [True, True, False]  # still limited, not wide open
