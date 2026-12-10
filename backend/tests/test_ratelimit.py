"""The login limiter through its public API."""
from __future__ import annotations

import threading

from app.auth.ratelimit import LoginRateLimiter


def test_a_concurrent_burst_cannot_exceed_the_limit():
    limiter = LoginRateLimiter(lambda: 1000.0)
    allowed: list[int] = []
    barrier = threading.Barrier(40)

    def guess() -> None:
        barrier.wait()
        if limiter.attempt(("login", "a", "ip")) == 0:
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
        assert limiter.attempt(("login", "x", "ip")) == 0
    assert limiter.attempt(("login", "x", "ip")) > 0
    assert limiter.attempt(("change-password", "x", "ip")) == 0
    limiter.clear(("login", "x", "ip"))
    assert limiter.attempt(("login", "x", "ip")) == 0
