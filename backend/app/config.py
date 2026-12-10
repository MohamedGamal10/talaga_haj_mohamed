"""Settings come from environment variables (prefix TALAGA_) or a .env file.

Server and offline differ only here (MODE), never in separate code."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TALAGA_", env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "sqlite:///./potato_storage.db"
    secret_key: str = ""
    mode: Literal["server", "offline"] = "server"
    cookie_secure: bool = True
    debug: bool = False
    backup_dir: Path | None = None  # default: a "backups" folder next to the database file
