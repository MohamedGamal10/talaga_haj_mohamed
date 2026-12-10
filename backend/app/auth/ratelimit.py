"""Login rate limit: N attempts per window for one (scope, username, IP), kept in memory.

An attempt is counted up front, under one lock, and forgotten again by clear() when it succeeds.
So a burst of parallel guesses cannot slip past the limit between a check and a record.
The scope keeps buckets apart (login vs change-password), so no username can fill another's.
One process only (that is how the app runs). Old attempts are dropped as time passes and the
table is swept now and then, so memory stays bounded however many names are tried."""
from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable

Key = tuple[str, str, str]  # (scope, lowercased username, client IP)


class LoginRateLimiter:
    def __init__(self, clock: Callable[[], float], max_attempts: int = 5, window_seconds: int = 15 * 60,
                 max_keys: int = 10_000) -> None:
        self._clock, self.max_attempts, self.window, self._max_keys = clock, max_attempts, window_seconds, max_keys
        self._attempts: dict[Key, deque[float]] = {}
        self._lock = threading.Lock()

    def _live(self, key: Key, now: float) -> deque[float]:
        times = self._attempts.get(key)
        if times is None:
            return deque()
        while times and now - times[0] >= self.window:
            times.popleft()
        if not times:
            del self._attempts[key]
        return times

    def attempt(self, key: Key) -> int:
        """Count one attempt. Returns 0 when it may go ahead, else the seconds to wait (nothing is counted)."""
        with self._lock:
            now = self._clock()
            times = self._live(key, now)
            if len(times) >= self.max_attempts:
                return max(1, int(times[0] + self.window - now) + 1)
            if len(self._attempts) >= self._max_keys:
                for k in list(self._attempts):
                    self._live(k, now)
                while len(self._attempts) >= self._max_keys:  # all still live: forget the oldest name
                    del self._attempts[next(iter(self._attempts))]
            self._attempts.setdefault(key, deque()).append(now)
            return 0

    def clear(self, key: Key) -> None:
        with self._lock:
            self._attempts.pop(key, None)
