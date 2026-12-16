"""Settings come from environment variables (prefix TALAGA_) or a .env file.

Server and offline differ only here (MODE), never in separate code."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TALAGA_", env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "sqlite:///./potato_storage.db"
    secret_key: str = ""
    mode: Literal["server", "offline"] = "server"
    cookie_secure: bool = True  # offline mode runs on http://localhost, so it defaults to False there
    debug: bool = False
    # login limits: failures counted per (username, IP), per username from any IP, and per IP over all usernames
    login_max_attempts: int = Field(default=5, ge=1)  # per (username, IP) in the window
    login_account_max_attempts: int = Field(default=20, ge=1)  # per username, any IP, login + change-password
    login_ip_max_attempts: int = Field(default=30, ge=1)  # per IP, any username
    login_window_seconds: int = Field(default=15 * 60, ge=1)
    login_lockout_seconds: int = Field(default=15 * 60, ge=1)  # how long the account and IP counters lock once exceeded
    login_max_buckets: int = Field(default=10_000, ge=10)  # table size; only expired buckets are ever removed
    frontend_dist: Path | None = DEFAULT_FRONTEND_DIST  # built frontend; nothing is served if it has no index.html
    backup_dir: Path | None = None  # default: a "backups" folder next to the database file

    @model_validator(mode="after")
    def _offline_cookies_work_over_http(self) -> Settings:
        if self.mode == "offline" and "cookie_secure" not in self.model_fields_set:
            self.cookie_secure = False
        return self
