"""Configuration loader (no secrets in repo)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    env: str
    db_url: str
    redis_url: str
    master_key: str


def load_settings() -> Settings:
    """Load from environment. Missing secrets stay empty in local/dev."""
    return Settings(
        env=os.environ.get("ZZ_ENV", "dev"),
        db_url=os.environ.get("ZZ_DB_URL", ""),
        redis_url=os.environ.get("ZZ_REDIS_URL", "redis://127.0.0.1:6379/0"),
        master_key=os.environ.get("ZZ_MASTER_KEY", ""),
    )
