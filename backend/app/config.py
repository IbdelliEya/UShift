from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings, read from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://shiftsync:shiftsync@localhost:5432/shiftsync"
    secret_key: str = "change-me-in-production-please-use-a-long-random-string"
    access_token_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    environment: str = "development"
    # Shift times are local times of the business; used for the live "Today" board.
    timezone: str = "Africa/Tunis"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        # Render gives "postgres://..." or "postgresql://..."; SQLAlchemy needs the driver name.
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value[len("postgresql://"):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def check_production_secret(self) -> None:
        if self.environment == "production" and (
            self.secret_key.startswith("change-me") or len(self.secret_key) < 32
        ):
            raise RuntimeError("SECRET_KEY must be a random string of at least 32 characters in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
