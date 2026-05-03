from bridge.config import get_settings


def test_bridge_default_settings_load() -> None:
    settings = get_settings()
    assert settings.bridge_id == "owner-bridge-local"
    assert settings.bridge_token == "dev-bridge-token"
    assert settings.anki_connect_url == "http://localhost:8765"
