from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str
    db_pool_min: int = 2
    db_pool_max: int = 10
    media_database_url: str = ""

    # Redis : les événements y sont publiés, Realtime les lit
    redis_url: str = "redis://redis:6379/0"

    message_max_length: int = 4000
    history_page_size: int = 50


@lru_cache
def get_settings() -> Settings:
    # Échoue explicitement au démarrage si une variable indispensable manque.
    return Settings()  # type: ignore[call-arg]