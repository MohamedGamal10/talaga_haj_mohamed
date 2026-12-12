"""Login rate limit: failed attempts counted in memory, in three kinds of counter.

* pair: one (scope, username, IP). `max_pair` attempts per window, then wait until the oldest expires.
* account: one username from any IP, shared by the login and change-password scopes.
* ip: one IP across all usernames.
An account or IP counter that is exceeded locks for `lockout` seconds.

An attempt is counted up front in every counter, under one lock, so a burst of parallel guesses cannot
slip past between a check and a record. It is refused (and counted nowhere) when any counter is blocked,
and the wait is the longest one. When the attempt succeeds, succeed() clears its own pair counter and
takes the attempt back out of the account and IP counters, so those count failures only.

The table is bounded: only expired buckets are removed. When it is full of live or blocked ones, new
attempts are refused (with the wait until the first bucket expires), so a client cannot flush a counter
by sending junk usernames. One process only (that is how the app runs)."""
from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

Key = tuple[str, str, str]  # (kind or scope, normalised username, client IP)

ACCOUNT, IP = "account", "ip"


def normalize_username(username: str) -> str:
    """The form used for the lookup, uniqueness and the limiter: trimmed, ASCII letters lowercased
    (the same as SQLite's lower(), which the unique index uses)."""
    return username.strip().translate({c: c + 32 for c in range(ord("A"), ord("Z") + 1)})


def account_key(username: str) -> Key:
    return (ACCOUNT, normalize_username(username), "")


def ip_key(ip: str) -> Key:
    return (IP, "", ip)


def pair_key(scope: str, username: str, ip: str) -> Key:
    return (scope, normalize_username(username), ip)


def keys_for(scope: str, username: str, ip: str) -> list[Key]:
    return [pair_key(scope, username, ip), account_key(username), ip_key(ip)]


@dataclass
class _Bucket:
    times: deque[float] = field(default_factory=deque)
    blocked_until: float = 0.0


class LoginRateLimiter:
    def __init__(self, clock: Callable[[], float], max_attempts: int = 5, window_seconds: int = 15 * 60,
                 max_keys: int = 10_000, account_max_attempts: int = 20, ip_max_attempts: int = 30,
                 lockout_seconds: int = 15 * 60) -> None:
        self._clock, self.window, self._max_keys, self.lockout = clock, window_seconds, max_keys, lockout_seconds
        self._max = {ACCOUNT: account_max_attempts, IP: ip_max_attempts}
        self._default_max = max_attempts
        self._buckets: dict[Key, _Bucket] = {}
        self._lock = threading.Lock()

    def _limit(self, key: Key) -> int:
        return self._max.get(key[0], self._default_max)

    def _expire(self, key: Key, now: float) -> _Bucket | None:
        """The bucket with its old attempts dropped; removed from the table when nothing live is left."""
        bucket = self._buckets.get(key)
        if bucket is None:
            return None
        while bucket.times and now - bucket.times[0] >= self.window:
            bucket.times.popleft()
        if not bucket.times and bucket.blocked_until <= now:
            del self._buckets[key]
            return None
        return bucket

    def _wait(self, key: Key, now: float) -> int:
        """Seconds to wait for this counter (0 when it lets the attempt through). May start a lockout."""
        bucket = self._expire(key, now)
        if bucket is None:
            return 0
        if bucket.blocked_until > now:
            return int(bucket.blocked_until - now) + 1
        if len(bucket.times) >= self._limit(key):
            if key[0] in self._max:
                bucket.blocked_until = now + self.lockout
                return int(self.lockout) + 1
            return max(1, int(bucket.times[0] + self.window - now) + 1)
        return 0

    def attempt(self, keys: Sequence[Key]) -> int:
        """Count one attempt in every key. Returns 0 when it may go ahead, else the seconds to wait
        (nothing is counted then)."""
        with self._lock:
            now = self._clock()
            wait = max((self._wait(k, now) for k in keys), default=0)
            if wait:
                return wait
            new = [k for k in keys if k not in self._buckets]
            if new and len(self._buckets) + len(new) > self._max_keys:
                for k in list(self._buckets):
                    self._expire(k, now)
                if len(self._buckets) + len(new) > self._max_keys:  # all live or blocked: never evict them
                    soonest = min(max(b.times[-1] + self.window if b.times else 0.0, b.blocked_until)
                                  for b in self._buckets.values())
                    return max(1, int(soonest - now) + 1)
            for k in keys:
                self._buckets.setdefault(k, _Bucket()).times.append(now)
            return 0

    def succeed(self, own: Key, shared: Sequence[Key]) -> None:
        """The attempt just counted was right: clear its own pair counter and take it back out of the shared ones."""
        with self._lock:
            self._buckets.pop(own, None)
            now = self._clock()
            for k in shared:
                bucket = self._buckets.get(k)
                if bucket is not None and bucket.times:
                    bucket.times.pop()  # this attempt is the newest one only when nobody raced; close enough, a
                    # concurrent failure just swaps places with it in a counter that counts the same total
                    self._expire(k, now)
