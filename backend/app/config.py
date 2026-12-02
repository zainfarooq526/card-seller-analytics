from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://cards:cards@localhost:5432/cards"
    secret_key: str = "dev-secret-change-me"
    # set to true behind https so the session cookie is only sent over TLS
    cookie_secure: bool = False

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-haiku-4-5"

    # prophet or baseline. Prophet had the lower error in docs/forecast-backtest.md.
    # If Prophet isn't installed the app quietly uses the baseline.
    forecast_model: str = "prophet"


@lru_cache
def get_settings() -> Settings:
    return Settings()
