from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class BackendSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ANKI_", env_file=".env", extra="ignore")

    # Server
    app_name: str = "German Anki Helper"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # Database
    database_url: str = "sqlite+aiosqlite:///./dev.db"

    # LLM Provider
    llm_provider: str = "mock"
    llm_api_key: Optional[str] = None
    llm_model: str = "gpt-4o"
    llm_temperature: float = 0.2

    # Bootstrap user identity
    user_id: str = "00000000-0000-0000-0000-000000000001"
    user_name: str = "Default User"

    # Bridge
    bridge_token_secret: str = "dev-secret-change-in-production"

    # Local defaults
    default_deck: str = "Deutsch::Aktiver_Wortschatz"
    anki_connect_url: str = "http://localhost:8765"


settings = BackendSettings()


@lru_cache
def get_settings() -> BackendSettings:
    return settings
