"""The login limiter through its public API."""
from __future__ import annotations

import threading

from app.auth.ratelimit import LoginRateLimiter, keys_for


def test_a_concurrent_burst_cannot_exceed_the_limit():
    limiter = LoginRateLimiter(lambda: 1000.0)
    allowed: list[int] = []
    barrier = threading.Barrier(40)

    def guess() -> None:
        barrier.wait()
        if limiter.attempt([("login", "a", "ip")]) == 0:
            allowed.append(1)

    threads = [threading.Thread(target=guess) for _ in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(allowed) == 5


def test_scopes_do_not_share_a_bucket_and_clear_resets_one():
    limiter = LoginRateLimiter(lambda: 1000.0)
    for _ in range(5):
        assert limiter.attempt([("login", "x", "ip")]) == 0
    assert limiter.attempt([("login", "x", "ip")]) > 0
    assert limiter.attempt([("change-password", "x", "ip")]) == 0
    limiter.succeed(("login", "x", "ip"), [])
    assert limiter.attempt([("login", "x", "ip")]) == 0


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_the_account_counter_blocks_across_ips_and_is_shared_by_both_scopes():
    clock = Clock()
    limiter = LoginRateLimiter(clock, account_max_attempts=4, ip_max_attempts=100)
    assert limiter.attempt(keys_for("login", "Alice", "1.1.1.1")) == 0
    assert limiter.attempt(keys_for("login", "alice", "1.1.1.2")) == 0
    assert limiter.attempt(keys_for("change-password", "ALICE", "1.1.1.3")) == 0
    assert limiter.attempt(keys_for("login", "alice", "1.1.1.4")) == 0
    wait = limiter.attempt(keys_for("login", "alice", "1.1.1.5"))
    assert wait == 15 * 60 + 1  # the default lockout
    assert limiter.attempt(keys_for("change-password", "alice", "1.1.1.6")) > 0
    assert limiter.attempt(keys_for("login", "bob", "1.1.1.7")) == 0
    clock.now += 15 * 60 + 1
    assert limiter.attempt(keys_for("login", "alice", "1.1.1.5")) == 0


def test_the_ip_counter_blocks_across_usernames():
    limiter = LoginRateLimiter(Clock(), account_max_attempts=100, ip_max_attempts=3)
    for name in ("a", "b", "c"):
        assert limiter.attempt(keys_for("login", name, "9.9.9.9")) == 0
    assert limiter.attempt(keys_for("login", "d", "9.9.9.9")) > 0
    assert limiter.attempt(keys_for("login", "d", "8.8.8.8")) == 0


def test_a_refused_attempt_counts_nowhere_and_the_longest_wait_wins():
    clock = Clock()
    limiter = LoginRateLimiter(clock, max_attempts=2, window_seconds=100, account_max_attempts=3,
                               ip_max_attempts=100, lockout_seconds=1000)
    for _ in range(2):
        assert limiter.attempt(keys_for("login", "a", "ip1")) == 0
    assert limiter.attempt(keys_for("login", "a", "ip1")) == 101  # the pair counter alone
    assert limiter.attempt(keys_for("login", "a", "ip2")) == 0  # third account attempt
    assert limiter.attempt(keys_for("login", "a", "ip1")) == 1001  # account lockout (longer) beats pair wait


def test_success_gives_the_attempt_back_to_the_shared_counters():
    limiter = LoginRateLimiter(Clock(), account_max_attempts=2, ip_max_attempts=2)
    for _ in range(5):
        keys = keys_for("login", "a", "ip")
        assert limiter.attempt(keys) == 0
        limiter.succeed(keys[0], keys[1:])


def test_a_full_table_never_evicts_live_or_blocked_buckets_and_refuses_new_attempts():
    clock = Clock()
    limiter = LoginRateLimiter(clock, max_attempts=1, window_seconds=100, max_keys=6)
    first = keys_for("login", "victim", "ip0")
    assert limiter.attempt(first) == 0
    assert limiter.attempt(first) > 0  # blocked
    assert limiter.attempt(keys_for("login", "u1", "ip1")) == 0  # 6 buckets now
    wait = limiter.attempt(keys_for("login", "u2", "ip2"))
    assert wait > 0  # refused, nothing evicted
    assert limiter.attempt(first) > 0  # still blocked: it was not flushed
    clock.now += 101
    assert limiter.attempt(keys_for("login", "u2", "ip2")) == 0  # expired buckets make room
