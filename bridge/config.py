from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class BridgeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BRIDGE_", env_file=".env", extra="ignore")

    # Backend connection
    backend_url: str = "http://localhost:8000"
    bridge_token: str = "dev-bridge-token"
    bridge_id: str = "owner-bridge-local"

    # Local Anki
    target_deck: str = "Deutsch::Aktiver_Wortschatz"
    anki_connect_url: str = "http://localhost:8765"

    # Polling
    poll_interval_seconds: int = 10
    claim_lease_minutes: int = 5

    # Reserved for future fail-closed deck policy/config variants.
    fail_on_deck_mismatch: Optional[bool] = None


bridge_settings = BridgeSettings()


@lru_cache
def get_settings() -> BridgeSettings:
    return bridge_settings
