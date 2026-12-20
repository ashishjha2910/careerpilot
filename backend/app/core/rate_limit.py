"""Sliding-window rate limiters.

- RateLimiter: in-process, used as a fallback and in unit tests.
- PersistentRateLimiter: the same interface backed by PostgreSQL, used by the app so limits survive a
  restart and are shared across worker processes.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Protocol


class Limiter(Protocol):
    def hit(self, key: str) -> bool: ...
    def retry_after(self, key: str) -> int: ...
    def reset(self, key: str | None = None) -> None: ...


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("limit must be >= 1 and window_seconds > 0")
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        return hits

    def hit(self, key: str) -> bool:
        """Record an attempt. Returns False if the key is over its limit (attempt not recorded)."""
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def retry_after(self, key: str) -> int:
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) < self.limit:
                return 0
            return max(1, int(self.window - (now - hits[0])) + 1)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


class PersistentRateLimiter:
    """Sliding-window limiter stored in PostgreSQL (`rate_limit_hits`), so limits survive a restart and are
    shared by every worker. Same interface as RateLimiter.

    Each check runs in its own short transaction, serialised per key with a transaction-level advisory lock,
    so two concurrent attempts can't both slip under the limit. If the database can't be reached the
    limiter falls back to an in-memory RateLimiter rather than letting every request through.
    """

    def __init__(self, bucket: str, limit: int, window_seconds: float, session_factory: Callable | None = None):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("limit must be >= 1 and window_seconds > 0")
        self.bucket = bucket
        self.limit = limit
        self.window = window_seconds
        self._session_factory = session_factory
        self._fallback = RateLimiter(limit, window_seconds)

    def _session(self):
        if self._session_factory is None:
            from app.database.session import SessionLocal  # imported lazily: unit tests don't need a database

            self._session_factory = SessionLocal
        return self._session_factory()

    def _run(self, fn, fallback):
        from sqlalchemy.exc import SQLAlchemyError

        db = self._session()
        try:
            result = fn(db)
            db.commit()
            return result
        except SQLAlchemyError:
            db.rollback()
            logging.getLogger("jobpilot.rate_limit").warning("rate_limit_db_unavailable", extra={"bucket": self.bucket})
            return fallback()
        finally:
            db.close()

    def _lock_and_prune(self, db, key: str) -> int:
        from sqlalchemy import text

        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"{self.bucket}:{key}"})
        db.execute(text("DELETE FROM rate_limit_hits WHERE bucket = :b AND key = :k "
                        "AND hit_at <= now() - make_interval(secs => :w)"), {"b": self.bucket, "k": key, "w": self.window})
        return db.execute(text("SELECT count(*) FROM rate_limit_hits WHERE bucket = :b AND key = :k"),
                          {"b": self.bucket, "k": key}).scalar_one()

    def hit(self, key: str) -> bool:
        from sqlalchemy import text

        def go(db):
            if self._lock_and_prune(db, key) >= self.limit:
                return False
            db.execute(text("INSERT INTO rate_limit_hits (bucket, key) VALUES (:b, :k)"), {"b": self.bucket, "k": key})
            return True

        return self._run(go, lambda: self._fallback.hit(key))

    def retry_after(self, key: str) -> int:
        from sqlalchemy import text

        def go(db):
            if self._lock_and_prune(db, key) < self.limit:
                return 0
            oldest_age = db.execute(text("SELECT EXTRACT(EPOCH FROM now() - min(hit_at)) FROM rate_limit_hits "
                                         "WHERE bucket = :b AND key = :k"), {"b": self.bucket, "k": key}).scalar_one()
            return max(1, int(self.window - float(oldest_age)) + 1)

        return self._run(go, lambda: self._fallback.retry_after(key))

    def reset(self, key: str | None = None) -> None:
        from sqlalchemy import text

        def go(db):
            if key is None:
                db.execute(text("DELETE FROM rate_limit_hits WHERE bucket = :b"), {"b": self.bucket})
            else:
                db.execute(text("DELETE FROM rate_limit_hits WHERE bucket = :b AND key = :k"), {"b": self.bucket, "k": key})

        self._run(go, lambda: None)
        self._fallback.reset(key)
