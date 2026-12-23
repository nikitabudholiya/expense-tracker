"""All settings come from environment variables (or a local .env file)."""
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://postgres:postgres@localhost:5432/expenses"
    exchange_api_url: str = "https://api.frankfurter.dev/v1"
    exchange_timeout_seconds: float = 5.0
    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def use_async_driver(cls, url: str) -> str:
        # Hosts hand out postgres:// URLs; SQLAlchemy async needs the driver named.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix):]
        return url


settings = Settings()
