from app.config import Settings


def test_cookies_are_secure_by_default_and_plain_http_in_offline_mode(monkeypatch):
    monkeypatch.delenv("TALAGA_COOKIE_SECURE", raising=False)
    assert Settings(_env_file=None).cookie_secure is True
    assert Settings(_env_file=None, mode="server").cookie_secure is True
    assert Settings(_env_file=None, mode="offline").cookie_secure is False


def test_an_explicit_cookie_secure_wins_in_either_mode():
    assert Settings(_env_file=None, mode="offline", cookie_secure=True).cookie_secure is True
    assert Settings(_env_file=None, mode="server", cookie_secure=False).cookie_secure is False
