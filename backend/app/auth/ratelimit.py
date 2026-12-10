"""Login rate limit: N failures per window for one (username, IP), kept in memory.

One process only (that is how the app runs). Old failures are dropped as time passes and the
table is swept now and then, so memory stays bounded however many names are tried."""
from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable

Key = tuple[str, str]


class LoginRateLimiter:
    def __init__(self, clock: Callable[[], float], max_failures: int = 5, window_seconds: int = 15 * 60,
                 max_keys: int = 10_000) -> None:
        self._clock, self.max_failures, self.window, self._max_keys = clock, max_failures, window_seconds, max_keys
        self._failures: dict[Key, deque[float]] = {}
        self._lock = threading.Lock()

    def _live(self, key: Key, now: float) -> deque[float]:
        times = self._failures.get(key)
        if times is None:
            return deque()
        while times and now - times[0] >= self.window:
            times.popleft()
        if not times:
            del self._failures[key]
        return times

    def retry_after(self, key: Key) -> int:
        """Seconds until a new attempt is allowed; 0 when allowed now."""
        with self._lock:
            now = self._clock()
            times = self._live(key, now)
            if len(times) < self.max_failures:
                return 0
            return max(1, int(times[0] + self.window - now) + 1)

    def record_failure(self, key: Key) -> None:
        with self._lock:
            now = self._clock()
            if len(self._failures) >= self._max_keys:
                for k in list(self._failures):
                    self._live(k, now)
                while len(self._failures) >= self._max_keys:  # all still live: forget the oldest name
                    del self._failures[next(iter(self._failures))]
            self._failures.setdefault(key, deque()).append(now)
            while len(self._failures[key]) > self.max_failures:
                self._failures[key].popleft()  # nothing is gained by remembering more

    def clear(self, key: Key) -> None:
        with self._lock:
            self._failures.pop(key, None)
