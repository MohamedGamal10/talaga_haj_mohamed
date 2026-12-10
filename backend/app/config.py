"""Settings come from environment variables (prefix ALOMDA_) or a .env file.

Server and offline differ only here (MODE), never in separate code."""
from __future__ import annotations

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ALOMDA_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./potato_storage.db"
    secret_key: str = ""
    mode: Literal["server", "offline"] = "server"
    cookie_secure: bool = True
    debug: bool = False
    testing: bool = False
