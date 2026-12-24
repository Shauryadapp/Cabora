
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class settings(BaseSettings):
    app_name: str = "Taxi App API"
    app_env: str = "development"

    database_url: str = "sqlite+aiosqlite:///./taxi_app.db"

    jwt_secret_key: str
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> settings:
    return settings()  # type: ignore[call-arg]  # Loaded from environment or .env


settings = get_settings()
