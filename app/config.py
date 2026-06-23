"""Centralised settings loaded from environment / .env file."""
from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "jobscraper"
    job_ttl_days: int = 30
    host: str = "0.0.0.0"
    port: int = 8000
    scrape_workers: int = 4


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
