"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql+psycopg://qelms:qelms@localhost:5432/qelms"
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 480
    # Whether visitors may create their own read-only account, and how many may do so per hour in total.
    allow_signup: bool = True
    signups_per_hour: int = Field(default=20, ge=1)
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    # Hard ceiling for simulated qubits; statevector cost doubles with each one.
    max_qubits: int = Field(default=20, ge=4, le=24)
    worker_poll_seconds: float = 1.0
    worker_stale_seconds: int = 90

    seed_admin_password: str | None = None
    seed_planner_password: str | None = None
    seed_viewer_password: str | None = None

    @field_validator("database_url")
    @classmethod
    def _use_psycopg3(cls, value: str) -> str:
        # Hosting providers usually hand out postgres:// URLs.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator("seed_admin_password", "seed_planner_password", "seed_viewer_password")
    @classmethod
    def _blank_is_unset(cls, value: str | None) -> str | None:
        return value or None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
