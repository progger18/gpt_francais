from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "production", "test"] = "development"
    app_name: str = "Francais Platform"
    public_base_url: str = "http://localhost:8000"
    dev_auth_enabled: bool = True
    cookie_secure: bool = False
    session_ttl_hours: int = 168
    db_pool_size: int = 3
    db_max_overflow: int = 1

    database_url: str = "postgresql+asyncpg://francais:francais@localhost:5432/francais"
    redis_url: str = "redis://localhost:6379/0"
    redis_password: str = ""

    bot_token: str = ""
    telegram_client_id: str = ""
    telegram_client_secret: str = ""
    telegram_redirect_uri: str = ""

    data_dir: Path = Path("./data")
    tts_voice: str = "fr-FR-DeniseNeural"

    @property
    def telegram_oidc_enabled(self) -> bool:
        return bool(
            self.telegram_client_id
            and self.telegram_client_secret
            and self.telegram_redirect_uri
        )

    @property
    def development_login_enabled(self) -> bool:
        return self.app_env == "development" and self.dev_auth_enabled


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
