from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    allowed_origins: str = ""

    database_url: str
    db_pool_min: int = 2
    db_pool_max: int = 10
    media_database_url: str = ""

    oidc_issuer: str
    oidc_client_id: str
    oidc_client_secret: str
    oidc_redirect_uri: str
    frontend_url: str = "http://localhost:5173"

    session_secret: str = Field(min_length=32)
    session_ttl_seconds: int = 86400
    cookie_secure: bool = False

    message_max_length: int = 4000
    history_page_size: int = 50

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    # Échoue explicitement au démarrage si une variable indispensable manque.
    return Settings()  # type: ignore[call-arg]
