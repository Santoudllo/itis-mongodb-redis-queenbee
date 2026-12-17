"""Configuration des connexions et des limites techniques du chargement."""
from functools import lru_cache
from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_user: str = "queenbee"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "queenbee"
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_database: str = "queenbee_tp"
    redis_url: str = "redis://localhost:6379/0"
    redis_prefix: str = "queenbee:alerte:"
    temperature_rules_path: Path = Path("config/temperature_profiles.json")
    postgres_schema_path: Path = Path("scripts/postgres/001_schema.sql")
    max_batch_size: int = Field(default=1000, ge=1, le=10000)
    alert_max_days: int = Field(default=7, ge=1, le=365)
    mesures_retention_days: int = Field(default=90, ge=1, le=3650)


@lru_cache
def get_settings() -> Settings:
    return Settings()
